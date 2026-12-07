from datetime import datetime, timezone

from fastapi.testclient import TestClient

from app.main import app

def test_health_endpoint():
    with TestClient(app) as client:
        response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json()["live_offer_sources"] is False

def test_catalog_is_seeded():
    with TestClient(app) as client:
        response = client.get("/api/v1/products")
    assert response.status_code == 200
    names = {item["model_name"] for item in response.json()["items"]}
    assert "iPhone 17 Pro" in names
    assert "iPhone 16e" in names

def test_catalog_pagination_reports_total_and_pages():
    with TestClient(app) as client:
        response = client.get("/api/v1/products", params={"page": 2, "page_size": 3})
    assert response.status_code == 200
    body = response.json()
    assert body["count"] == 8
    assert body["page"] == 2
    assert body["page_size"] == 3
    assert body["pages"] == 3
    assert len(body["items"]) == 3


def test_unknown_product_returns_404():
    with TestClient(app) as client:
        response = client.get("/api/v1/products/not-a-real-model")
    assert response.status_code == 404

def test_recommendations_do_not_fabricate_offers():
    payload = {
        "profile": {
            "budget": "Nessun limite",
            "usage": "Social e messaggistica",
            "priority": "Equilibrio generale",
            "condition": "Entrambi",
            "brand": "Qualsiasi marca",
            "camera_priority": "Priorità alta"
        },
        "product_ids": ["apple-iphone-17-pro"]
    }
    with TestClient(app) as client:
        response = client.post("/api/v1/recommendations", json=payload)
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "insufficient_data"
    assert body["offers"] == []


def test_offer_endpoint_returns_only_verified_merchants_and_total_price(tmp_path, monkeypatch):
    from app import main

    monkeypatch.setattr(main, "DB_PATH", tmp_path / "test.sqlite3")
    main.initialize_database()
    with main.db_connection() as connection:
        connection.execute(
            "INSERT INTO variants (id, product_id, storage_gb, condition) VALUES (?, ?, ?, ?)",
            ("variant-test", "apple-iphone-17-pro", 256, "NEW"),
        )
        connection.execute(
            "INSERT INTO merchants (id, legal_name, website_domain, verification_status) VALUES (?, ?, ?, ?)",
            ("merchant-ok", "Negozio verificato", "verified.example", "VERIFIED"),
        )
        connection.execute(
            "INSERT INTO merchants (id, legal_name, website_domain, verification_status) VALUES (?, ?, ?, ?)",
            ("merchant-pending", "Negozio in attesa", "pending.example", "PENDING"),
        )
        for offer_id, merchant_id in [("offer-ok", "merchant-ok"), ("offer-pending", "merchant-pending")]:
            connection.execute(
                """INSERT INTO offers
                (id, variant_id, merchant_id, item_price, shipping_price, mandatory_fees,
                 currency, availability, offer_url, source_type, observed_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (offer_id, "variant-test", merchant_id, 999.0, 9.0, 2.0, "EUR", "IN_STOCK",
                 "https://example.com/product", "test_fixture", datetime.now(timezone.utc).isoformat()),
            )
    with main.db_connection() as connection:
        connection.execute(
            """INSERT INTO offers
            (id, variant_id, merchant_id, item_price, shipping_price, mandatory_fees,
             offer_url, source_type, observed_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            ("offer-stale", "variant-test", "merchant-ok", 899.0, 0.0, 0.0,
             "https://example.com/old", "test_fixture", "2020-01-01T00:00:00Z"),
        )
        connection.execute(
            """INSERT INTO offers
            (id, variant_id, merchant_id, item_price, shipping_price, mandatory_fees,
             offer_url, source_type, observed_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            ("offer-missing-shipping", "variant-test", "merchant-ok", 799.0, None, 0.0,
             "https://example.com/incomplete", "test_fixture", datetime.now(timezone.utc).isoformat()),
        )
        connection.execute(
            """INSERT INTO offers
            (id, variant_id, merchant_id, item_price, shipping_price, mandatory_fees,
             offer_url, source_type, observed_at, expires_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            ("offer-expired", "variant-test", "merchant-ok", 699.0, 0.0, 0.0,
             "https://example.com/expired", "test_fixture", datetime.now(timezone.utc).isoformat(),
             "2020-01-01T00:00:00Z"),
        )
    with TestClient(main.app) as client:
        response = client.get("/api/v1/offers", params={"variant_id": "variant-test"})
    assert response.status_code == 200
    body = response.json()
    assert body["count"] == 1
    assert body["items"][0]["merchant_id"] == "merchant-ok"
    assert body["items"][0]["total_price"] == 1010.0


def test_recommendations_rank_only_eligible_verified_offers(tmp_path, monkeypatch):
    from app import main

    monkeypatch.setattr(main, "DB_PATH", tmp_path / "recommendations.sqlite3")
    main.initialize_database()
    with main.db_connection() as connection:
        connection.execute(
            "INSERT INTO variants (id, product_id, storage_gb, condition) VALUES (?, ?, ?, ?)",
            ("variant-recommend", "apple-iphone-17-pro", 256, "NEW"),
        )
        connection.execute(
            "INSERT INTO merchants (id, legal_name, website_domain, verification_status) VALUES (?, ?, ?, ?)",
            ("merchant-recommend", "Negozio verificato", "verified.example", "VERIFIED"),
        )
        connection.execute(
            """INSERT INTO offers
            (id, variant_id, merchant_id, item_price, shipping_price, mandatory_fees,
             currency, availability, offer_url, source_type, observed_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            ("offer-recommend", "variant-recommend", "merchant-recommend", 999.0, 9.0, 2.0,
             "EUR", "IN_STOCK", "https://example.com/product", "AWIN_CSV",
             datetime.now(timezone.utc).isoformat()),
        )
    payload = {
        "profile": {
            "budget": "Nessun limite",
            "usage": "Social e messaggistica",
            "priority": "Equilibrio generale",
            "condition": "Nuovo",
            "brand": "Apple",
            "camera_priority": "Media"
        },
        "product_ids": ["apple-iphone-17-pro"]
    }
    with TestClient(main.app) as client:
        response = client.post("/api/v1/recommendations", json=payload)
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "offers_found"
    assert body["recommendations"][0]["total_price"] == 1010.0
    assert body["recommendations"][0]["trueprice_score"] is None
    assert body["ranking_basis"] == "total_price_only_preliminary"
    assert body["live_offer_sources"] is False


def test_merchant_review_requires_admin_key(tmp_path, monkeypatch):
    from app import main

    monkeypatch.setattr(main, "DB_PATH", tmp_path / "review.sqlite3")
    monkeypatch.setenv("TRUEPRICE_ADMIN_API_KEY", "test-secret")
    main.initialize_database()
    with main.db_connection() as connection:
        connection.execute(
            "INSERT INTO merchants (id, legal_name, website_domain) VALUES (?, ?, ?)",
            ("merchant-review", "Negozio da verificare", "shop.example"),
        )
    payload = {
        "decision": "VERIFIED",
        "reviewer": "admin test",
        "legal_name": "Societa Test SRL",
        "vat_number": "IT12345678901",
        "evidence_urls": ["https://shop.example/legal"],
        "return_policy_url": "https://shop.example/returns",
        "warranty_policy_url": "https://shop.example/warranty",
        "support_contact": "support@shop.example",
        "manual_checks_confirmed": True,
    }
    with TestClient(main.app) as client:
        denied = client.post(
            "/api/v1/admin/merchants/merchant-review/review",
            json=payload,
            headers={"X-Admin-Key": "wrong"},
        )
        accepted = client.post(
            "/api/v1/admin/merchants/merchant-review/review",
            json=payload,
            headers={"X-Admin-Key": "test-secret"},
        )
        verified_list = client.get(
            "/api/v1/admin/merchants",
            params={"status": "VERIFIED"},
            headers={"X-Admin-Key": "test-secret"},
        )
    assert denied.status_code == 401
    assert accepted.status_code == 200
    assert accepted.json()["verification_status"] == "VERIFIED"
    assert verified_list.status_code == 200
    assert verified_list.json()["count"] == 1


def test_merchant_cannot_be_verified_without_manual_checks(tmp_path, monkeypatch):
    from app import main

    monkeypatch.setattr(main, "DB_PATH", tmp_path / "review-required.sqlite3")
    monkeypatch.setenv("TRUEPRICE_ADMIN_API_KEY", "test-secret")
    main.initialize_database()
    with main.db_connection() as connection:
        connection.execute(
            "INSERT INTO merchants (id, legal_name, website_domain) VALUES (?, ?, ?)",
            ("merchant-review", "Negozio da verificare", "shop.example"),
        )
    payload = {
        "decision": "VERIFIED",
        "reviewer": "admin test",
        "legal_name": "Societa Test SRL",
        "evidence_urls": ["https://shop.example/legal"],
        "manual_checks_confirmed": False,
    }
    with TestClient(main.app) as client:
        response = client.post(
            "/api/v1/admin/merchants/merchant-review/review",
            json=payload,
            headers={"X-Admin-Key": "test-secret"},
        )
    assert response.status_code == 422


def test_variant_endpoint_returns_empty_list_for_known_product(tmp_path, monkeypatch):
    from app import main

    monkeypatch.setattr(main, "DB_PATH", tmp_path / "variants.sqlite3")
    main.initialize_database()
    with TestClient(main.app) as client:
        response = client.get("/api/v1/products/apple-iphone-17-pro/variants")
    assert response.status_code == 200
    assert response.json() == {"items": [], "count": 0}
