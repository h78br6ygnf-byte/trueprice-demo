from __future__ import annotations

import hmac
import json
import os
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = Path(os.getenv("TRUEPRICE_DB", BASE_DIR / "trueprice.sqlite3"))
SEED_PRODUCTS = [
    ("apple-iphone-17-pro", "Apple", "iPhone 17 Pro"),
    ("apple-iphone-17-pro-max", "Apple", "iPhone 17 Pro Max"),
    ("apple-iphone-17", "Apple", "iPhone 17"),
    ("apple-iphone-16-pro", "Apple", "iPhone 16 Pro"),
    ("apple-iphone-16-pro-max", "Apple", "iPhone 16 Pro Max"),
    ("apple-iphone-air", "Apple", "iPhone Air"),
    ("apple-iphone-16", "Apple", "iPhone 16"),
    ("apple-iphone-16e", "Apple", "iPhone 16e"),
]

app = FastAPI(
    title="TRUEPRICE API",
    version="0.1.0",
    description="Starter API for the TRUEPRICE smartphone prototype. No live offers are connected.",
)

# Restrict CORS in production using TRUEPRICE_ALLOWED_ORIGINS.
allowed_origins = [
    item.strip()
    for item in os.getenv("TRUEPRICE_ALLOWED_ORIGINS", "http://localhost:3000").split(",")
    if item.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "Authorization", "X-Admin-Key"],
)


@contextmanager
def db_connection():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        yield connection
        connection.commit()
    finally:
        connection.close()


def initialize_database() -> None:
    with db_connection() as connection:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS products (
                id TEXT PRIMARY KEY,
                brand TEXT NOT NULL,
                model_name TEXT NOT NULL,
                category TEXT NOT NULL DEFAULT 'smartphone',
                active INTEGER NOT NULL DEFAULT 1
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS variants (
                id TEXT PRIMARY KEY,
                product_id TEXT NOT NULL REFERENCES products(id),
                storage_gb INTEGER,
                color TEXT,
                condition TEXT NOT NULL CHECK(condition IN ('NEW','REFURBISHED','USED')),
                grade TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS merchants (
                id TEXT PRIMARY KEY,
                legal_name TEXT NOT NULL,
                vat_number TEXT,
                website_domain TEXT NOT NULL,
                verification_status TEXT NOT NULL DEFAULT 'PENDING'
                    CHECK(verification_status IN ('PENDING','VERIFIED','REJECTED','SUSPENDED')),
                verification_evidence TEXT NOT NULL DEFAULT '[]',
                verified_at TEXT,
                reviewed_at TEXT,
                return_policy_url TEXT,
                warranty_policy_url TEXT,
                support_contact TEXT
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS offers (
                id TEXT PRIMARY KEY,
                variant_id TEXT NOT NULL REFERENCES variants(id),
                merchant_id TEXT NOT NULL REFERENCES merchants(id),
                item_price REAL NOT NULL CHECK(item_price >= 0),
                shipping_price REAL,
                mandatory_fees REAL,
                currency TEXT NOT NULL DEFAULT 'EUR',
                availability TEXT NOT NULL DEFAULT 'UNKNOWN',
                offer_url TEXT NOT NULL,
                source_type TEXT NOT NULL,
                observed_at TEXT NOT NULL,
                expires_at TEXT,
                warranty_months INTEGER,
                return_window_days INTEGER,
                active INTEGER NOT NULL DEFAULT 1
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS evidence (
                id TEXT PRIMARY KEY,
                entity_type TEXT NOT NULL,
                entity_id TEXT NOT NULL,
                field_name TEXT NOT NULL,
                source_url TEXT NOT NULL,
                observed_at TEXT NOT NULL,
                verification_status TEXT NOT NULL,
                notes TEXT
            )
            """
        )
        connection.executemany(
            "INSERT OR IGNORE INTO products (id, brand, model_name) VALUES (?, ?, ?)",
            SEED_PRODUCTS,
        )


@app.on_event("startup")
def startup() -> None:
    initialize_database()


class SmartBuyProfile(BaseModel):
    budget: str
    usage: str
    priority: str
    condition: Literal["Nuovo", "Ricondizionato", "Entrambi"]
    brand: str
    camera_priority: str


class RecommendationRequest(BaseModel):
    profile: SmartBuyProfile
    product_ids: list[str] = Field(default_factory=list, max_length=30)


class MerchantReviewRequest(BaseModel):
    decision: Literal["VERIFIED", "REJECTED", "SUSPENDED"]
    reviewer: str = Field(min_length=3, max_length=120)
    legal_name: str = Field(min_length=2, max_length=200)
    vat_number: str | None = Field(default=None, max_length=40)
    evidence_urls: list[str] = Field(default_factory=list, min_length=1, max_length=12)
    return_policy_url: str | None = None
    warranty_policy_url: str | None = None
    support_contact: str | None = Field(default=None, max_length=200)
    manual_checks_confirmed: bool = False


@app.get("/api/v1/health")
def health():
    return {"status": "ok", "service": "trueprice-api", "live_offer_sources": False}


@app.get("/api/v1/products")
def list_products(
    query: str | None = Query(default=None, max_length=80),
    brand: str | None = Query(default=None, max_length=40),
    page: int = Query(default=1, ge=1, le=10000),
    page_size: int = Query(default=20, ge=1, le=100),
):
    where = ["active = 1"]
    params: list[str] = []
    if query and query.strip():
        where.append("model_name LIKE ?")
        params.append(f"%{query.strip()}%")
    if brand and brand.strip():
        where.append("brand = ? COLLATE NOCASE")
        params.append(brand.strip())

    where_sql = " AND ".join(where)
    offset = (page - 1) * page_size
    with db_connection() as connection:
        total = connection.execute(
            f"SELECT COUNT(*) FROM products WHERE {where_sql}", params
        ).fetchone()[0]
        rows = connection.execute(
            f"SELECT id, brand, model_name, category FROM products WHERE {where_sql} "
            "ORDER BY brand, model_name LIMIT ? OFFSET ?",
            [*params, page_size, offset],
        ).fetchall()
    return {
        "items": [dict(row) for row in rows],
        "count": total,
        "page": page,
        "page_size": page_size,
        "pages": (total + page_size - 1) // page_size,
    }


@app.get("/api/v1/products/{product_id}/variants")
def list_variants(product_id: str):
    with db_connection() as connection:
        product = connection.execute(
            "SELECT id FROM products WHERE id = ? AND active = 1", (product_id,)
        ).fetchone()
        if product is None:
            raise HTTPException(status_code=404, detail="Prodotto non trovato")
        rows = connection.execute(
            "SELECT id, product_id, storage_gb, color, condition, grade FROM variants WHERE product_id = ? ORDER BY condition, storage_gb",
            (product_id,),
        ).fetchall()
    return {"items": [dict(row) for row in rows], "count": len(rows)}


@app.get("/api/v1/products/{product_id}")
def get_product(product_id: str):
    with db_connection() as connection:
        row = connection.execute(
            "SELECT id, brand, model_name, category FROM products WHERE id = ? AND active = 1",
            (product_id,),
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Prodotto non trovato")
    return dict(row)


@app.get("/api/v1/offers")
def list_offers(variant_id: str = Query(min_length=1, max_length=100)):
    # Only offers from currently verified merchants are ever returned.
    with db_connection() as connection:
        rows = connection.execute(
            """
            SELECT o.id, o.variant_id, o.merchant_id, m.legal_name AS merchant_name,
                   m.website_domain, o.item_price, o.shipping_price, o.mandatory_fees,
                   o.currency, o.availability, o.offer_url, o.observed_at, o.expires_at,
                   o.warranty_months, o.return_window_days
            FROM offers o
            JOIN merchants m ON m.id = o.merchant_id
            WHERE o.variant_id = ?
              AND o.active = 1
              AND m.verification_status = 'VERIFIED'
              AND o.shipping_price IS NOT NULL
              AND o.mandatory_fees IS NOT NULL
              AND o.currency = 'EUR'
              AND o.availability IN ('IN_STOCK', 'LIMITED')
              AND (o.expires_at IS NULL OR datetime(o.expires_at) > CURRENT_TIMESTAMP)
              AND datetime(o.observed_at) >= datetime('now', '-24 hours')
            ORDER BY (o.item_price + o.shipping_price + o.mandatory_fees) ASC
            """,
            (variant_id,),
        ).fetchall()
    items = []
    for row in rows:
        item = dict(row)
        item["total_price"] = round(
            item.pop("item_price") + item.pop("shipping_price") + item.pop("mandatory_fees"), 2
        )
        items.append(item)
    return {"items": items, "count": len(items), "policy": "verified_merchants_only"}


@app.get("/api/v1/merchants/{merchant_id}/verification")
def merchant_verification(merchant_id: str):
    with db_connection() as connection:
        row = connection.execute(
            "SELECT id, legal_name, website_domain, verification_status, verified_at, reviewed_at FROM merchants WHERE id = ?",
            (merchant_id,),
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Negozio non trovato")
    return dict(row)


@app.get("/api/v1/admin/merchants")
def list_admin_merchants(
    status: Literal["PENDING", "VERIFIED", "REJECTED", "SUSPENDED"] = "PENDING",
    limit: int = Query(default=50, ge=1, le=100),
    x_admin_key: str | None = Header(default=None, alias="X-Admin-Key"),
):
    configured_key = os.getenv("TRUEPRICE_ADMIN_API_KEY")
    if not configured_key:
        raise HTTPException(status_code=503, detail="Revisione amministrativa non configurata")
    if not x_admin_key or not hmac.compare_digest(x_admin_key, configured_key):
        raise HTTPException(status_code=401, detail="Credenziali amministrative non valide")
    with db_connection() as connection:
        rows = connection.execute(
            """SELECT id, legal_name, vat_number, website_domain, verification_status,
                      verified_at, reviewed_at
               FROM merchants WHERE verification_status = ?
               ORDER BY legal_name LIMIT ?""",
            (status, limit),
        ).fetchall()
    return {"items": [dict(row) for row in rows], "count": len(rows), "status": status}


@app.post("/api/v1/admin/merchants/{merchant_id}/review")
def review_merchant(
    merchant_id: str,
    review: MerchantReviewRequest,
    x_admin_key: str | None = Header(default=None, alias="X-Admin-Key"),
):
    configured_key = os.getenv("TRUEPRICE_ADMIN_API_KEY")
    if not configured_key:
        raise HTTPException(status_code=503, detail="Revisione amministrativa non configurata")
    if not x_admin_key or not hmac.compare_digest(x_admin_key, configured_key):
        raise HTTPException(status_code=401, detail="Credenziali amministrative non valide")

    if review.decision == "VERIFIED":
        required = [
            review.legal_name,
            review.vat_number,
            review.return_policy_url,
            review.warranty_policy_url,
            review.support_contact,
        ]
        if not review.manual_checks_confirmed or any(not item for item in required):
            raise HTTPException(
                status_code=422,
                detail="Per verificare il negozio servono partita IVA, garanzia, resi, contatto e conferma dei controlli manuali",
            )
        urls = [*review.evidence_urls, review.return_policy_url, review.warranty_policy_url]
        if any(not url.startswith("https://") for url in urls):
            raise HTTPException(status_code=422, detail="Le prove devono usare URL HTTPS")

    with db_connection() as connection:
        merchant = connection.execute(
            "SELECT id FROM merchants WHERE id = ?", (merchant_id,)
        ).fetchone()
        if merchant is None:
            raise HTTPException(status_code=404, detail="Negozio non trovato")
        connection.execute(
            """UPDATE merchants SET verification_status = ?, legal_name = ?, vat_number = ?,
            verification_evidence = ?, verified_at = ?, reviewed_at = CURRENT_TIMESTAMP,
            return_policy_url = ?, warranty_policy_url = ?, support_contact = ?
            WHERE id = ?""",
            (
                review.decision,
                review.legal_name,
                review.vat_number,
                json.dumps(review.evidence_urls),
                None,
                review.return_policy_url,
                review.warranty_policy_url,
                review.support_contact,
                merchant_id,
            ),
        )
        if review.decision == "VERIFIED":
            connection.execute(
                "UPDATE merchants SET verified_at = CURRENT_TIMESTAMP WHERE id = ?",
                (merchant_id,),
            )
        connection.execute(
            """INSERT INTO evidence
            (id, entity_type, entity_id, field_name, source_url, observed_at, verification_status, notes)
            VALUES (?, 'merchant', ?, 'manual_review', ?, CURRENT_TIMESTAMP, ?, ?)""",
            (
                "review-" + merchant_id + "-" + str(int(time.time())),
                merchant_id,
                review.evidence_urls[0],
                review.decision,
                "Revisore: " + review.reviewer + "; conferma controlli manuali: " + str(review.manual_checks_confirmed),
            ),
        )
    return {"merchant_id": merchant_id, "verification_status": review.decision, "reviewer": review.reviewer}


@app.post("/api/v1/recommendations")
def recommendations(request: RecommendationRequest):
    # Until calibrated product/offer scoring is available, return a transparent
    # shortlist ordered by total price only; never label it a TRUEPRICE score.
    conditions = {
        "Nuovo": ["NEW"],
        "Ricondizionato": ["REFURBISHED"],
        "Entrambi": ["NEW", "REFURBISHED"],
    }[request.profile.condition]

    budget = request.profile.budget.lower()
    max_price = None
    if "400" in budget and "700" not in budget and ("fino" in budget or "under" in budget):
        max_price = 400.0
    elif "400" in budget and "700" in budget:
        max_price = 700.0
    elif "700" in budget and "1.000" in budget:
        max_price = 1000.0

    with db_connection() as connection:
        if request.product_ids:
            placeholders = ",".join("?" for _ in request.product_ids)
            found = connection.execute(
                f"SELECT id FROM products WHERE active = 1 AND id IN ({placeholders})",
                request.product_ids,
            ).fetchall()
            found_ids = {row["id"] for row in found}
            missing = [item for item in request.product_ids if item not in found_ids]
            if missing:
                raise HTTPException(status_code=422, detail={"unknown_product_ids": missing})

        where = [
            "p.active = 1",
            "v.condition IN (" + ",".join("?" for _ in conditions) + ")",
            "o.active = 1",
            "m.verification_status = 'VERIFIED'",
            "o.currency = 'EUR'",
            "o.availability IN ('IN_STOCK', 'LIMITED')",
            "o.shipping_price IS NOT NULL",
            "o.mandatory_fees IS NOT NULL",
            "datetime(o.observed_at) >= datetime('now', '-24 hours')",
            "(o.expires_at IS NULL OR datetime(o.expires_at) > CURRENT_TIMESTAMP)",
        ]
        params: list[object] = list(conditions)
        if request.product_ids:
            where.append("p.id IN (" + ",".join("?" for _ in request.product_ids) + ")")
            params.extend(request.product_ids)
        if request.profile.brand not in {"Qualsiasi marca", "Any", "any", ""}:
            where.append("p.brand = ? COLLATE NOCASE")
            params.append(request.profile.brand)
        if max_price is not None:
            where.append("(o.item_price + o.shipping_price + o.mandatory_fees) <= ?")
            params.append(max_price)

        rows = connection.execute(
            """SELECT p.id AS product_id, p.brand, p.model_name, v.id AS variant_id,
                      v.storage_gb, v.color, v.condition, v.grade,
                      o.id AS offer_id, o.item_price, o.shipping_price, o.mandatory_fees,
                      o.currency, o.availability, o.offer_url, o.observed_at,
                      o.warranty_months, o.return_window_days, o.source_type,
                      m.id AS merchant_id, m.legal_name AS merchant_name, m.website_domain
               FROM offers o
               JOIN variants v ON v.id = o.variant_id
               JOIN products p ON p.id = v.product_id
               JOIN merchants m ON m.id = o.merchant_id
               WHERE """ + " AND ".join(where) + """
               ORDER BY (o.item_price + o.shipping_price + o.mandatory_fees) ASC
               LIMIT 100""",
            params,
        ).fetchall()

    recommendations = []
    for index, row in enumerate(rows, start=1):
        item = dict(row)
        total = round(item.pop("item_price") + item.pop("shipping_price") + item.pop("mandatory_fees"), 2)
        item["total_price"] = total
        item["preliminary_rank"] = index
        item["trueprice_score"] = None
        item["score_status"] = "not_calculated"
        recommendations.append(item)

    return {
        "status": "offers_found" if recommendations else "insufficient_data",
        "message": (
            "Offerte ammissibili trovate. Ordine preliminare per prezzo totale; TRUEPRICE SCORE non ancora calcolato."
            if recommendations else
            "Nessuna offerta ammissibile: servono fonte recente, prezzo completo in EUR, disponibilità e negozio verificato."
        ),
        "recommendations": recommendations,
        "offers": recommendations,
        "ranking_basis": "total_price_only_preliminary",
        "trueprice_score_available": False,
        "live_offer_sources": False,
        "offers_available": bool(recommendations),
        "profile": request.profile.model_dump(),
    }
