from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query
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
    allow_headers=["Content-Type", "Authorization"],
)


@contextmanager
def db_connection():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    try:
        yield connection
        connection.commit()
    finally:
        connection.close()


def initialize_database() -> None:
    with db_connection() as connection:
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


@app.get("/api/v1/health")
def health():
    return {"status": "ok", "service": "trueprice-api", "live_offer_sources": False}


@app.get("/api/v1/products")
def list_products(
    query: str | None = Query(default=None, max_length=80),
    brand: str | None = Query(default=None, max_length=40),
):
    sql = "SELECT id, brand, model_name, category FROM products WHERE active = 1"
    params: list[str] = []
    if query:
        sql += " AND model_name LIKE ?"
        params.append(f"%{query.strip()}%")
    if brand:
        sql += " AND brand = ? COLLATE NOCASE"
        params.append(brand.strip())
    sql += " ORDER BY brand, model_name"
    with db_connection() as connection:
        rows = connection.execute(sql, params).fetchall()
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


@app.post("/api/v1/recommendations")
def recommendations(request: RecommendationRequest):
    # Deliberately no fabricated ranking: the offer engine stays disabled
    # until authorized sources and verified merchants are configured.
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
    return {
        "status": "insufficient_data",
        "message": "Le fonti di offerte autorizzate non sono ancora collegate.",
        "recommendations": [],
        "offers": [],
        "profile": request.profile.model_dump(),
        "live_offer_sources": False,
    }
