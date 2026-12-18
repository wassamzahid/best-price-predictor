from __future__ import annotations

import json
import os
import sqlite3
import tempfile
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from app.adapters.base import ProductOffer

DEFAULT_STORES = (
    ("daraz", "Daraz.pk", "https://www.daraz.pk", "#f85606"),
    ("priceoye", "PriceOye.pk", "https://priceoye.pk", "#0d6efd"),
    ("telemart", "Telemart.pk", "https://www.telemart.pk", "#1d4ed8"),
    ("homeshopping", "HomeShopping.pk", "https://homeshopping.pk", "#0284c7"),
    ("shophive", "Shophive.com", "https://www.shophive.com", "#0369a1"),
)


def default_db_path() -> Path:
    """Return writable SQLite path (uses system temp dir /tmp on serverless filesystems)."""
    configured = os.getenv("LOCAL_DB_PATH", "").strip()
    if configured:
        return Path(configured)
    if os.getenv("VERCEL"):
        return Path(tempfile.gettempdir()) / "best_price_predictor.db"
    return Path(__file__).resolve().parent.parent.parent / "data" / "best_price_predictor.db"


class LocalDatabaseService:
    """SQLite persistence for verified Pakistani store prices and price history."""

    def __init__(self, db_path: str | Path | None = None) -> None:
        self.db_path = Path(db_path) if db_path else default_db_path()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS stores (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    slug TEXT NOT NULL UNIQUE,
                    name TEXT NOT NULL,
                    website_url TEXT NOT NULL,
                    badge_color TEXT NOT NULL DEFAULT '#0d6efd'
                );

                CREATE TABLE IF NOT EXISTS products (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    brand TEXT NOT NULL DEFAULT 'Unknown',
                    model TEXT NOT NULL DEFAULT 'Unknown',
                    category TEXT NOT NULL DEFAULT 'General',
                    specifications TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL,
                    UNIQUE(name, model)
                );

                CREATE TABLE IF NOT EXISTS store_offers (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
                    store_id INTEGER NOT NULL REFERENCES stores(id) ON DELETE CASCADE,
                    product_title TEXT NOT NULL,
                    price REAL NOT NULL CHECK(price >= 0),
                    delivery_fee REAL NOT NULL DEFAULT 0 CHECK(delivery_fee >= 0),
                    delivery_estimate TEXT NOT NULL DEFAULT '2-5 business days',
                    in_stock INTEGER NOT NULL DEFAULT 1,
                    product_url TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    UNIQUE(product_id, store_id)
                );

                CREATE TABLE IF NOT EXISTS price_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
                    store_id INTEGER NOT NULL REFERENCES stores(id) ON DELETE CASCADE,
                    price REAL NOT NULL CHECK(price >= 0),
                    delivery_fee REAL NOT NULL DEFAULT 0 CHECK(delivery_fee >= 0),
                    total_price REAL NOT NULL CHECK(total_price >= 0),
                    currency TEXT NOT NULL DEFAULT 'PKR',
                    product_url TEXT NOT NULL,
                    recorded_at TEXT NOT NULL
                );
                """
            )
            conn.executemany(
                """
                INSERT INTO stores (slug, name, website_url, badge_color)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(slug) DO UPDATE SET
                    name = excluded.name,
                    website_url = excluded.website_url,
                    badge_color = excluded.badge_color
                """,
                DEFAULT_STORES,
            )

    def list_stores(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT id, slug, name, website_url, badge_color FROM stores ORDER BY name ASC"
            ).fetchall()
            return [dict(row) for row in rows]

    def save_offer(
        self,
        *,
        product_name: str,
        brand: str,
        model: str,
        category: str,
        store_slug: str,
        product_title: str,
        price: float,
        delivery_fee: float,
        product_url: str,
        delivery_estimate: str = "2-5 business days",
        in_stock: bool = True,
        specifications: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        """Insert or update a verified store offer and log a price history snapshot."""
        now_iso = datetime.now(timezone.utc).isoformat()
        specs_json = json.dumps(specifications or {})
        clean_name = product_name.strip()
        clean_brand = (brand or "Unknown").strip()
        clean_model = (model or "Unknown").strip()
        clean_category = (category or "General").strip()
        clean_title = (product_title or clean_name).strip()
        clean_estimate = (delivery_estimate or "2-5 business days").strip()
        total_price = float(price) + float(delivery_fee)

        with self._connect() as conn:
            store_row = conn.execute(
                "SELECT id, slug, name FROM stores WHERE slug = ?",
                (store_slug.strip().lower(),),
            ).fetchone()
            if not store_row:
                raise ValueError(f"Unsupported store '{store_slug}'.")

            conn.execute(
                """
                INSERT INTO products (name, brand, model, category, specifications, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(name, model) DO UPDATE SET
                    brand = excluded.brand,
                    category = excluded.category
                """,
                (clean_name, clean_brand, clean_model, clean_category, specs_json, now_iso),
            )
            product_row = conn.execute(
                "SELECT id FROM products WHERE name = ? AND model = ?",
                (clean_name, clean_model),
            ).fetchone()

            product_id = product_row["id"]
            store_id = store_row["id"]

            conn.execute(
                """
                INSERT INTO store_offers (
                    product_id, store_id, product_title, price, delivery_fee,
                    delivery_estimate, in_stock, product_url, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(product_id, store_id) DO UPDATE SET
                    product_title = excluded.product_title,
                    price = excluded.price,
                    delivery_fee = excluded.delivery_fee,
                    delivery_estimate = excluded.delivery_estimate,
                    in_stock = excluded.in_stock,
                    product_url = excluded.product_url,
                    updated_at = excluded.updated_at
                """,
                (
                    product_id,
                    store_id,
                    clean_title,
                    float(price),
                    float(delivery_fee),
                    clean_estimate,
                    1 if in_stock else 0,
                    product_url.strip(),
                    now_iso,
                ),
            )

            offer_row = conn.execute(
                "SELECT id FROM store_offers WHERE product_id = ? AND store_id = ?",
                (product_id, store_id),
            ).fetchone()

            conn.execute(
                """
                INSERT INTO price_history (
                    product_id, store_id, price, delivery_fee, total_price,
                    currency, product_url, recorded_at
                )
                VALUES (?, ?, ?, ?, ?, 'PKR', ?, ?)
                """,
                (
                    product_id,
                    store_id,
                    float(price),
                    float(delivery_fee),
                    total_price,
                    product_url.strip(),
                    now_iso,
                ),
            )

            return {
                "offer_id": offer_row["id"],
                "product_id": product_id,
                "store_name": store_row["name"],
                "total_price": total_price,
                "updated_at": now_iso,
            }

    def list_offers(self) -> list[dict[str, Any]]:
        """List all verified store offers joined with product and store metadata."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT
                    o.id AS offer_id,
                    p.id AS product_id,
                    p.name AS product_name,
                    p.brand,
                    p.model,
                    p.category,
                    s.slug AS store_slug,
                    s.name AS store_name,
                    s.badge_color,
                    o.product_title,
                    o.price,
                    o.delivery_fee,
                    (o.price + o.delivery_fee) AS total_price,
                    o.delivery_estimate,
                    o.in_stock,
                    o.product_url,
                    o.updated_at
                FROM store_offers o
                JOIN products p ON p.id = o.product_id
                JOIN stores s ON s.id = o.store_id
                ORDER BY p.name ASC, total_price ASC
                """
            ).fetchall()
            result = []
            for row in rows:
                item = dict(row)
                item["in_stock"] = bool(item["in_stock"])
                result.append(item)
            return result

    def delete_offer(self, offer_id: int) -> bool:
        """Delete a saved verified store offer by ID."""
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM store_offers WHERE id = ?", (offer_id,))
            return cur.rowcount > 0

    def find_matching_offers(
        self,
        *,
        query: str = "",
        brand: str = "",
        model: str = "",
        category: str = "",
        search_keywords: list[str] | None = None,
        variant: str = "",
    ) -> list[ProductOffer]:
        """Return verified local DB offers with variant-aware phone & tech accuracy scoring."""
        stop_words = {
            "unknown",
            "general",
            "the",
            "and",
            "with",
            "for",
            "unbranded",
            "generic",
            "non",
            "branded",
            "no",
            "brand",
            "item",
            "product",
            "not",
            "visible",
            "standard",
        }
        variant_markers = {
            "pro", "plus", "ultra", "max", "mini", "lite", "5g", "fe", "se",
            "4gb", "6gb", "8gb", "12gb", "16gb", "64gb", "128gb", "256gb", "512gb", "1tb",
            "20w", "33w", "45w", "65w", "67w", "100w", "10000mah", "20000mah",
        }

        keywords_text = " ".join(search_keywords or [])
        raw_text = f"{query} {brand} {model} {variant} {category} {keywords_text}".lower()
        for ch in "-_/,()[]":
            raw_text = raw_text.replace(ch, " ")

        search_tokens = [
            tok for tok in raw_text.split() if len(tok) >= 2 and tok not in stop_words
        ]
        if not search_tokens:
            return []

        search_token_set = set(search_tokens)
        query_variants = search_token_set & variant_markers

        all_offers = self.list_offers()
        if not all_offers:
            return []

        # Score products with extra weight for exact model + RAM/storage/wattage variant match
        product_scores: dict[int, int] = {}
        for item in all_offers:
            pid = item["product_id"]
            if pid in product_scores:
                continue
            model_lower = item["model"].lower()
            brand_lower = item["brand"].lower()
            cat_lower = item["category"].lower()
            haystack = (
                f"{item['product_name']} {item['product_title']} "
                f"{brand_lower} {model_lower} {cat_lower}"
            ).lower()
            for ch in "-_/,()[]":
                haystack = haystack.replace(ch, " ")
            haystack_tokens = set(haystack.split())

            score = 0
            for tok in search_token_set:
                if tok in model_lower and model_lower not in stop_words:
                    score += 5
                if tok == brand_lower and brand_lower not in stop_words:
                    score += 4
                if tok in cat_lower and cat_lower not in stop_words:
                    score += 2
                if tok in haystack_tokens:
                    score += 2

            # Reward matching exact variant markers (e.g. 8gb, 256gb, pro, 5g)
            item_variants = haystack_tokens & variant_markers
            score += 4 * len(query_variants & item_variants)
            # Mildly penalize conflicting tier qualifiers when query explicitly specifies one
            for tier in ("pro", "plus", "ultra", "max", "lite"):
                if (tier in query_variants) != (tier in item_variants) and (query_variants or item_variants):
                    score -= 3

            product_scores[pid] = score

        best_pid = max(product_scores, key=lambda k: product_scores[k])
        if product_scores[best_pid] < 2:
            return []

        matched_rows = [row for row in all_offers if row["product_id"] == best_pid]
        return [
            ProductOffer(
                store_slug=row["store_slug"],
                store_name=row["store_name"],
                store_url=f"https://www.{row['store_slug']}.pk",
                product_title=row["product_title"],
                price=float(row["price"]),
                delivery_fee=float(row["delivery_fee"]),
                total_price=float(row["total_price"]),
                currency="PKR",
                product_url=row["product_url"],
                delivery_estimate=row["delivery_estimate"],
                in_stock=bool(row["in_stock"]),
                is_demo=False,
                data_source="Verified Local Database",
                badge_color=row["badge_color"],
            )
            for row in matched_rows
        ]

    def count_offers(self) -> int:
        with self._connect() as conn:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM store_offers").fetchone()
            return int(row["cnt"]) if row else 0
