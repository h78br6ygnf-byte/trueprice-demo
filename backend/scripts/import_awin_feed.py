from __future__ import annotations

"""Import an authorized Awin CSV product feed into TRUEPRICE.

Every newly discovered advertiser is PENDING. Importing a feed never verifies
a merchant and never makes an offer publicly visible by itself.
"""

import argparse
import csv
import hashlib
import re
import sqlite3
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.main import DB_PATH, SEED_PRODUCTS, initialize_database  # noqa: E402

ALIASES = {
    "deep_link": ("deep_link", "product_url", "purl", "url"),
    "product_name": ("product_name", "name", "title"),
    "price": ("price", "product_price", "sale_price"),
    "currency": ("currency", "price_currency"),
    "shipping": ("delivery_cost", "shipping_price", "delcost", "shipping"),
    "fees": ("mandatory_fees", "additional_fees", "fees"),
    "condition": ("condition", "product_condition"),
    "storage": ("storage", "storage_gb", "capacity"),
    "color": ("colour", "color"),
    "advertiser_id": ("advertiser_id", "merchant_id", "shop_id"),
    "advertiser_name": ("advertiser_name", "merchant_name", "merchant", "shop_name"),
    "domain": ("advertiser_domain", "merchant_domain", "domain", "shop_domain"),
    "availability": ("instock", "availability", "stock_status"),
    "product_id": ("product_id", "pid", "sku"),
}

def field(row: dict[str, str], key: str) -> str:
    normalized = {str(k).strip().lower(): (v or "").strip() for k, v in row.items()}
    for alias in ALIASES[key]:
        if normalized.get(alias):
            return normalized[alias]
    return ""

def money(raw: str) -> float | None:
    if not raw:
        return None
    value = re.sub(r"[^0-9,.-]", "", raw.strip().replace(" ", ""))
    if not value:
        return None
    if "," in value and "." in value:
        if value.rfind(",") > value.rfind("."):
            value = value.replace(".", "").replace(",", ".")
        else:
            value = value.replace(",", "")
    elif "," in value:
        value = value.replace(",", ".")
    try:
        result = Decimal(value)
        if result < 0:
            return None
        return float(result.quantize(Decimal("0.01")))
    except InvalidOperation:
        return None

def storage_gb(raw: str, product_name: str) -> int | None:
    text = raw or product_name
    match = re.search(r"(?<!\d)(\d{2,4})\s*(?:GB|G|TB)(?![A-Z])", text, re.I)
    if not match:
        return None
    value = int(match.group(1))
    if re.search(r"TB", match.group(0), re.I):
        value *= 1024
    return value if value in {32, 64, 128, 256, 512, 1024, 2048} else None

def product_for(name: str) -> tuple[str, str] | None:
    normalized = re.sub(r"\s+", " ", name.lower()).strip()
    for product_id, brand, model in sorted(SEED_PRODUCTS, key=lambda x: len(x[2]), reverse=True):
        pattern = r"(?<![a-z0-9])" + re.escape(model.lower()) + r"(?![a-z0-9])"
        if re.search(pattern, normalized):
            return product_id, model
    return None

def condition_for(raw: str) -> str | None:
    value = raw.lower()
    is_refurbished = any(token in value for token in ("refurb", "ricond", "renewed", "recondition"))
    is_used = any(token in value for token in ("used", "usato", "second hand", "pre-owned"))
    is_new = any(token in value for token in ("new", "nuovo", "brand new"))
    if sum((is_refurbished, is_used, is_new)) != 1:
        return None
    if is_refurbished:
        return "REFURBISHED"
    if is_used:
        return "USED"
    return "NEW"

def domain_for(row: dict[str, str], link: str) -> str:
    domain = field(row, "domain")
    if domain:
        return domain.lower().removeprefix("www.")
    parsed = urlparse(link)
    return (parsed.hostname or "").lower().removeprefix("www.")

def stable_id(*parts: str) -> str:
    return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()[:32]

def main() -> int:
    parser = argparse.ArgumentParser(description="Import an authorized Awin CSV feed.")
    parser.add_argument("csv_file", type=Path, help="Downloaded Awin CSV feed")
    args = parser.parse_args()
    if not args.csv_file.is_file():
        parser.error("CSV file not found")
    initialize_database()
    imported = skipped = pending_merchants = 0
    with args.csv_file.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            parser.error("CSV feed has no header row")
        with sqlite3.connect(DB_PATH) as db:
            db.execute("PRAGMA foreign_keys = ON")
            for row in reader:
                name = field(row, "product_name")
                match = product_for(name)
                link = field(row, "deep_link")
                price = money(field(row, "price"))
                currency = field(row, "currency").upper()
                condition = condition_for(field(row, "condition"))
                domain = domain_for(row, link)
                advertiser_id = field(row, "advertiser_id")
                advertiser_name = field(row, "advertiser_name")
                if not match or not link.startswith("https://") or price is None or currency != "EUR" or not condition or not domain:
                    skipped += 1
                    continue

                product_id, model = match
                storage = storage_gb(field(row, "storage"), name)
                color = field(row, "color") or None
                variant_id = stable_id(product_id, str(storage or ""), color or "", condition)
                merchant_id = "awin-" + stable_id(advertiser_id or domain)
                legal_name = advertiser_name or domain
                shipping = money(field(row, "shipping"))
                fees = money(field(row, "fees"))
                raw_stock = field(row, "availability").lower()
                availability = "IN_STOCK" if raw_stock in {"1", "true", "in stock", "instock", "available"} else ("OUT_OF_STOCK" if raw_stock in {"0", "false", "out of stock", "outofstock", "unavailable"} else "UNKNOWN")
                feed_product_id = field(row, "product_id")
                offer_id = "awin-" + stable_id(merchant_id, feed_product_id or link, variant_id)

                db.execute(
                    """INSERT OR IGNORE INTO variants
                    (id, product_id, storage_gb, color, condition)
                    VALUES (?, ?, ?, ?, ?)""",
                    (variant_id, product_id, storage, color, condition),
                )
                before = db.total_changes
                db.execute(
                    """INSERT OR IGNORE INTO merchants
                    (id, legal_name, website_domain, verification_status)
                    VALUES (?, ?, ?, 'PENDING')""",
                    (merchant_id, legal_name, domain),
                )
                if db.total_changes > before:
                    pending_merchants += 1
                db.execute(
                    """INSERT INTO offers
                    (id, variant_id, merchant_id, item_price, shipping_price, mandatory_fees,
                     currency, availability, offer_url, source_type, observed_at, active)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'AWIN_CSV', strftime('%Y-%m-%dT%H:%M:%fZ','now'), 1)
                    ON CONFLICT(id) DO UPDATE SET
                    item_price=excluded.item_price,
                    shipping_price=excluded.shipping_price,
                    mandatory_fees=excluded.mandatory_fees,
                    availability=excluded.availability,
                    offer_url=excluded.offer_url,
                    observed_at=excluded.observed_at,
                    active=1""",
                    (offer_id, variant_id, merchant_id, price, shipping, fees, currency, availability, link),
                )
                db.execute(
                    """INSERT OR IGNORE INTO evidence
                    (id, entity_type, entity_id, field_name, source_url, observed_at, verification_status, notes)
                    VALUES (?, 'offer', ?, 'feed_import', ?, strftime('%Y-%m-%dT%H:%M:%fZ','now'), 'UNVERIFIED', ?)""",
                    (stable_id(offer_id, "feed_import"), offer_id, link,
                     f"Awin CSV import; product={name}; feed product id={feed_product_id}"),
                )
                imported += 1
            db.commit()

    print(f"Importate/aggiornate: {imported}; inserzioni saltate: {skipped}; nuovi negozi PENDING: {pending_merchants}")
    print("Nessun negozio è stato verificato automaticamente. Le offerte PENDING non sono pubblicabili.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
