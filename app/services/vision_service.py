from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from typing import Any

from app.adapters.base import find_demo_product_record, load_demo_catalog


@dataclass(slots=True)
class RecognizedProduct:
    """Structured product metadata extracted from an uploaded image."""

    product_name: str
    brand: str
    model: str
    category: str
    specifications: dict[str, str]
    recognition_mode: str
    confidence_note: str
    matched_demo_id: str | None = None
    is_branded: bool = True
    search_keywords: list[str] | None = None
    domain: str = "tech"
    variant: str = "Not visible"
    match_confidence: str = "medium"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class ProductVisionService:
    """Identifies products from images via Google Gemini API or transparent demo fallback."""

    def __init__(self, api_key: str | None = None, model_name: str = "gemini-3.5-flash-lite") -> None:
        if api_key is None:
            self.api_key = os.getenv("GEMINI_API_KEY", "").strip()
        else:
            self.api_key = api_key.strip()
        self.model_name = model_name.strip() or os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

    @property
    def is_gemini_configured(self) -> bool:
        return bool(self.api_key)

    def identify_product(
        self,
        *,
        image_bytes: bytes | None = None,
        mime_type: str = "",
        filename: str = "",
        hint_query: str = "",
        demo_product_id: str | None = None,
    ) -> RecognizedProduct:
        """Identify product attributes using Gemini when configured, else demo fallback."""
        if demo_product_id:
            return self._identify_from_demo_catalog(
                demo_product_id=demo_product_id,
                hint_query=hint_query,
                filename=filename,
                reason="Matched selected demo sample product.",
            )

        if self.is_gemini_configured and image_bytes:
            return self._identify_with_gemini(
                image_bytes=image_bytes,
                mime_type=mime_type,
                hint_query=hint_query,
            )

        return self._identify_from_demo_catalog(
            demo_product_id=None,
            hint_query=hint_query,
            filename=filename,
            reason=(
                "GEMINI_API_KEY is not configured; using local demo recognition "
                "(filename/keyword match or default sample)."
            ),
        )

    def _identify_with_gemini(
        self,
        *,
        image_bytes: bytes,
        mime_type: str,
        hint_query: str = "",
    ) -> RecognizedProduct:
        """Call Google Gemini multimodal API and parse structured JSON product fields."""
        try:
            from google import genai
            from google.genai import types
        except ImportError as exc:
            raise RuntimeError(
                "google-genai package is not installed. Run pip install -r requirements.txt."
            ) from exc

        client = genai.Client(api_key=self.api_key)
        user_name_block = (
            f"\nUser-provided product name (use this together with the image to verify the exact model and variant): '{hint_query}'\n"
            if hint_query.strip()
            else ""
        )
        prompt = (
            "You are a specialist product identifier for Pakistani online tech shopping platforms "
            "(Daraz.pk, PriceOye.pk, Telemart.pk, HomeShopping.pk, Shophive.com). "
            "This app specializes strictly in TWO areas:\n"
            "1) Mobile Phones (all brands including Samsung, Apple iPhone, Xiaomi, Redmi, POCO, "
            "Infinix, Tecno, itel, Oppo, Vivo, Realme, OnePlus, Nokia, Google Pixel, Motorola, Honor, QMobile).\n"
            "2) All Tech & Electronics (laptops, tablets, smartwatches, TWS earbuds, headphones, chargers, "
            "power banks, cables, speakers, keyboards, mice, monitors, SSDs, RAM, routers, gaming gear, cameras, "
            "including unbranded/generic tech accessories).\n"
            f"{user_name_block}\n"
            "Analyze the uploaded image carefully (look at camera module layout, logos, labels, ports, box text, "
            "and wattage/capacity markings) and return a STRICT JSON object with these keys:\n"
            "- domain: 'mobile_phone', 'tech', or 'other'\n"
            "- product_name: exact descriptive searchable name (e.g. 'itel A70 4GB 128GB', 'Anker 20W USB-C Charger')\n"
            "- brand: exact brand name, or 'Unbranded / Generic' if no logo/label is visible\n"
            "- model: exact model name/code if visible (e.g. 'A55 5G', 'Note 13 Pro', 'WH-1000XM5'), else 'Generic' or 'Not visible'\n"
            "- variant: RAM/storage, wattage, capacity, or screen size if visible (e.g. '8GB/256GB', '65W', '20000mAh'), else 'Not visible'\n"
            "- category: concise tech category (e.g. 'Smartphones', 'Laptops', 'Audio & Earbuds', 'Chargers & Power Banks', 'Computer Accessories')\n"
            "- is_branded: boolean\n"
            "- match_confidence: 'high', 'medium', or 'low' (be honest if the photo is blurry, angled, or lacks markings)\n"
            "- search_keywords: array of 2 to 4 concise exact store search queries (put the most accurate 'Brand Model' query FIRST)\n"
            "- specifications: object of 3 to 5 concise key-value string pairs visible or verified for that exact model. Do not guess hidden specs; use 'Not visible'."
        )

        response = client.models.generate_content(
            model=self.model_name,
            contents=[
                types.Part.from_bytes(data=image_bytes, mime_type=mime_type),
                prompt,
            ],
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.0,
            ),
        )

        raw_text = (response.text or "").strip()
        # Strip optional markdown code fences if a model wraps JSON output
        if raw_text.startswith("```"):
            lines = raw_text.splitlines()
            if lines and lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            raw_text = "\n".join(lines).strip()

        try:
            parsed = json.loads(raw_text)
        except json.JSONDecodeError as exc:
            raise RuntimeError("Gemini returned non-JSON recognition output.") from exc

        specs = parsed.get("specifications") or {}
        if not isinstance(specs, dict):
            specs = {"Details": str(specs)}

        raw_keywords = parsed.get("search_keywords") or []
        if isinstance(raw_keywords, list):
            search_keywords = [str(kw).strip() for kw in raw_keywords if str(kw).strip()][:5]
        else:
            search_keywords = []

        brand_val = str(parsed.get("brand") or "Unbranded / Generic").strip()
        is_branded = bool(parsed.get("is_branded")) if "is_branded" in parsed else (
            brand_val.lower() not in {"unknown", "unbranded", "generic", "unbranded / generic", "non-branded"}
        )

        domain_raw = str(parsed.get("domain") or "").strip().lower()
        if domain_raw not in {"mobile_phone", "tech", "other"}:
            cat_lower = str(parsed.get("category") or "").lower()
            domain_raw = "mobile_phone" if any(w in cat_lower for w in ("phone", "mobile")) else "tech"

        confidence_raw = str(parsed.get("match_confidence") or "medium").strip().lower()
        if confidence_raw not in {"high", "medium", "low"}:
            confidence_raw = "medium"

        variant_val = str(parsed.get("variant") or "Not visible").strip()

        return RecognizedProduct(
            product_name=str(parsed.get("product_name") or "Unidentified Product"),
            brand=brand_val,
            model=str(parsed.get("model") or "Unknown"),
            category=str(parsed.get("category") or "Tech & Electronics"),
            specifications={str(k): str(v) for k, v in specs.items()},
            recognition_mode="gemini",
            confidence_note=f"Identified using Google Gemini ({self.model_name}) — {confidence_raw.title()} confidence.",
            matched_demo_id=None,
            is_branded=is_branded,
            search_keywords=search_keywords,
            domain=domain_raw,
            variant=variant_val,
            match_confidence=confidence_raw,
        )

    def _identify_from_demo_catalog(
        self,
        *,
        demo_product_id: str | None,
        hint_query: str,
        filename: str,
        reason: str,
    ) -> RecognizedProduct:
        """Transparently match a demo catalog product without pretending it is live AI."""
        cleaned_filename = filename.rsplit(".", 1)[0].replace("_", " ").replace("-", " ")
        combined_hint = " ".join(part for part in (hint_query, cleaned_filename) if part).strip()

        record = find_demo_product_record(query=combined_hint, product_id=demo_product_id)
        if not record:
            products = load_demo_catalog().get("products", [])
            record = products[0] if products else None
            reason = (
                f"{reason} No keyword match found in image filename/hint, "
                "so the default demo sample product is shown."
            )

        if not record:
            return RecognizedProduct(
                product_name="Sample Product",
                brand="Unknown",
                model="N/A",
                category="Electronics",
                specifications={"Status": "Demo catalog empty"},
                recognition_mode="demo",
                confidence_note=reason,
                matched_demo_id=None,
            )

        brand_val = str(record["brand"])
        cat_lower = str(record.get("category") or "").lower()
        domain_val = "mobile_phone" if "smartphone" in cat_lower or "phone" in cat_lower else "tech"
        return RecognizedProduct(
            product_name=record["product_name"],
            brand=brand_val,
            model=record["model"],
            category=record["category"],
            specifications=dict(record.get("specifications", {})),
            recognition_mode="demo",
            confidence_note=f"Demo Mode: {reason}",
            matched_demo_id=record["id"],
            is_branded=brand_val.lower() not in {"unbranded", "generic", "unbranded / generic", "non-branded"},
            search_keywords=list(record.get("keywords", [])[:4]),
            domain=domain_val,
            variant=str(record.get("specifications", {}).get("RAM / Storage", "Standard")),
            match_confidence="high",
        )
