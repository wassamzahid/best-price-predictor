from __future__ import annotations

from flask import Blueprint, current_app, jsonify, request

from app.adapters.base import load_demo_catalog
from app.config import Config
from app.services import (
    ImageValidationError,
    LocalDatabaseService,
    ProductSearchService,
    ProductVisionService,
    SupabaseService,
    build_demo_price_history,
    validate_uploaded_image,
)

api_bp = Blueprint("api", __name__, url_prefix="/api")


@api_bp.get("/health")
def health():
    """Health check endpoint exposing non-sensitive configuration readiness."""
    return jsonify(
        {
            "status": "ok",
            "app": "Best Price Predictor",
            "services": Config.service_status(),
        }
    )


@api_bp.get("/demo-products")
def demo_products():
    """List demo sample products available for quick demonstration."""
    catalog = load_demo_catalog()
    items = [
        {
            "id": item["id"],
            "product_name": item["product_name"],
            "brand": item["brand"],
            "model": item["model"],
            "category": item["category"],
            "specifications": item.get("specifications", {}),
        }
        for item in catalog.get("products", [])
    ]
    return jsonify(
        {
            "is_demo_data": True,
            "notice": catalog.get("catalog_notice"),
            "products": items,
        }
    )


@api_bp.get("/history")
def price_history():
    """Return recent Supabase price history snapshots, or clearly labelled demo history."""
    product_id = (request.args.get("product_id") or "").strip() or None
    try:
        limit = max(1, min(int(request.args.get("limit", "20")), 100))
    except ValueError:
        limit = 20

    db_service = SupabaseService(
        url=current_app.config.get("SUPABASE_URL", ""),
        key=current_app.config.get("SUPABASE_KEY", ""),
    )
    if not db_service.is_configured:
        return jsonify(build_demo_price_history(product_id=product_id, limit=limit))

    result = db_service.fetch_recent_history(limit=limit)
    result["is_demo_data"] = False
    result["source"] = "supabase"
    return jsonify(result)


@api_bp.post("/compare")
def compare_product():
    """Validate uploaded image, identify product, and compare store prices."""
    file_storage = request.files.get("image")
    demo_product_id = (request.form.get("demo_product_id") or "").strip() or None
    hint_query = (request.form.get("hint") or "").strip()

    validated_image = None
    if file_storage and file_storage.filename:
        if not hint_query:
            return (
                jsonify(
                    {
                        "error": (
                            "Product name is required to verify the exact model "
                            "and generate the best results."
                        )
                    }
                ),
                400,
            )
        try:
            validated_image = validate_uploaded_image(
                file_storage,
                max_bytes=current_app.config["MAX_CONTENT_LENGTH"],
            )
        except ImageValidationError as exc:
            return jsonify({"error": str(exc)}), 400
    elif not demo_product_id:
        return (
            jsonify(
                {
                    "error": (
                        "Please upload a product image (JPG, JPEG, PNG, or WEBP) "
                        "or select a demo sample product."
                    )
                }
            ),
            400,
        )

    vision_service = ProductVisionService(
        api_key=current_app.config.get("GEMINI_API_KEY", ""),
        model_name=current_app.config.get("GEMINI_MODEL", "gemini-3.5-flash-lite"),
    )

    try:
        recognized = vision_service.identify_product(
            image_bytes=validated_image.data if validated_image else None,
            mime_type=validated_image.mime_type if validated_image else "",
            filename=validated_image.filename if validated_image else "",
            hint_query=hint_query,
            demo_product_id=demo_product_id,
        )
    except Exception as exc:  # noqa: BLE001
        return (
            jsonify(
                {
                    "error": "Product recognition failed. Verify your Gemini API configuration or try Demo Mode.",
                    "details": str(exc),
                }
            ),
            502,
        )

    local_db = LocalDatabaseService(current_app.config.get("LOCAL_DB_PATH"))
    search_service = ProductSearchService(
        use_live_apis=bool(current_app.config.get("USE_LIVE_STORE_APIS", False)),
        local_db=local_db,
    )
    summary = search_service.compare_prices(recognized)

    db_service = SupabaseService(
        url=current_app.config.get("SUPABASE_URL", ""),
        key=current_app.config.get("SUPABASE_KEY", ""),
    )
    persistence_info = db_service.record_comparison(summary)

    image_meta = (
        {
            "filename": validated_image.filename,
            "format": validated_image.image_format,
            "width": validated_image.width,
            "height": validated_image.height,
            "size_bytes": validated_image.size_bytes,
        }
        if validated_image
        else None
    )

    return jsonify(
        {
            "image": image_meta,
            "comparison": summary.to_dict(),
            "database": persistence_info,
        }
    )


@api_bp.get("/offers")
def list_verified_offers():
    """Return all user-managed verified store offers from the local SQLite database."""
    db = LocalDatabaseService(current_app.config.get("LOCAL_DB_PATH"))
    offers = db.list_offers()
    return jsonify({"count": len(offers), "offers": offers})


@api_bp.post("/offers")
def save_verified_offer():
    """Create or update a verified Pakistani store offer in SQLite."""
    payload = request.get_json(silent=True) or {}

    product_name = str(payload.get("product_name") or "").strip()
    store_slug = str(payload.get("store_slug") or "").strip().lower()
    product_url = str(payload.get("product_url") or "").strip()

    if not product_name:
        return jsonify({"error": "Product name is required."}), 400
    if not store_slug:
        return jsonify({"error": "Store selection is required."}), 400
    if not (product_url.startswith("http://") or product_url.startswith("https://")):
        return jsonify({"error": "Product link must start with http:// or https://."}), 400

    try:
        price = float(payload.get("price"))
        delivery_fee = float(payload.get("delivery_fee") or 0)
    except (TypeError, ValueError):
        return jsonify({"error": "Price and delivery fee must be valid numbers."}), 400

    if price < 0 or delivery_fee < 0:
        return jsonify({"error": "Price and delivery fee cannot be negative."}), 400

    db = LocalDatabaseService(current_app.config.get("LOCAL_DB_PATH"))
    try:
        saved = db.save_offer(
            product_name=product_name,
            brand=str(payload.get("brand") or "Unknown"),
            model=str(payload.get("model") or "Unknown"),
            category=str(payload.get("category") or "General"),
            store_slug=store_slug,
            product_title=str(payload.get("product_title") or product_name),
            price=price,
            delivery_fee=delivery_fee,
            product_url=product_url,
            delivery_estimate=str(payload.get("delivery_estimate") or "2-5 business days"),
            in_stock=bool(payload.get("in_stock", True)),
        )
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    return jsonify({"message": "Verified store price saved successfully.", "offer": saved}), 201


@api_bp.delete("/offers/<int:offer_id>")
def delete_verified_offer(offer_id: int):
    """Delete a verified store offer by ID."""
    db = LocalDatabaseService(current_app.config.get("LOCAL_DB_PATH"))
    if not db.delete_offer(offer_id):
        return jsonify({"error": "Offer not found."}), 404
    return jsonify({"message": "Verified store offer deleted."})
