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
