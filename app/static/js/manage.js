(() => {
    const form = document.getElementById("offerForm");
    if (!form) return;

    const alertBox = document.getElementById("manageAlert");
    const savedBody = document.getElementById("savedOffersBody");
    const savedCountBadge = document.getElementById("savedCountBadge");
    const priceInput = document.getElementById("price");
    const deliveryFeeInput = document.getElementById("deliveryFee");
    const totalCostPreview = document.getElementById("totalCostPreview");
    const resetBtn = document.getElementById("resetOfferBtn");
    const saveBtn = document.getElementById("saveOfferBtn");

    function formatPKR(value) {
        return "Rs. " + Number(value || 0).toLocaleString("en-PK", { maximumFractionDigits: 0 });
    }

    function escapeHtml(value) {
        const div = document.createElement("div");
        div.textContent = value == null ? "" : String(value);
        return div.innerHTML;
    }

    function showAlert(message, type = "danger") {
        alertBox.className = `alert alert-${type} py-2 small`;
        alertBox.textContent = message;
        alertBox.classList.remove("d-none");
    }

    function updateTotalPreview() {
        const total = Math.max(0, Number(priceInput.value || 0)) + Math.max(0, Number(deliveryFeeInput.value || 0));
        totalCostPreview.textContent = formatPKR(total);
    }

    function populateForm(offer) {
        document.getElementById("productName").value = offer.product_name || "";
        document.getElementById("brand").value = offer.brand || "";
        document.getElementById("model").value = offer.model || "";
        document.getElementById("category").value = offer.category || "";
        document.getElementById("storeSlug").value = offer.store_slug || "daraz";
        document.getElementById("productTitle").value = offer.product_title || "";
        priceInput.value = offer.price ?? "";
        deliveryFeeInput.value = offer.delivery_fee ?? 0;
        document.getElementById("deliveryEstimate").value = offer.delivery_estimate || "2-4 business days";
        document.getElementById("inStock").checked = Boolean(offer.in_stock);
        document.getElementById("productUrl").value = offer.product_url || "";
        updateTotalPreview();
        window.scrollTo({ top: 0, behavior: "smooth" });
    }

    async function loadOffers() {
        try {
            const res = await fetch("/api/offers");
            const data = await res.json();
            if (!res.ok) throw new Error(data.error || "Failed to load saved offers.");

            const offers = data.offers || [];
            savedCountBadge.textContent = `${offers.length} saved`;

            if (!offers.length) {
                savedBody.innerHTML = `
                    <tr>
                        <td colspan="4" class="text-center text-secondary py-4 small">
                            No verified store prices added yet. Use the form on the left to add real prices!
                        </td>
                    </tr>
                `;
                return;
            }

            const offersById = new Map(offers.map((item) => [String(item.offer_id), item]));

            savedBody.innerHTML = offers
                .map(
                    (offer) => `
                    <tr>
                        <td class="small">
                            <div class="fw-bold text-dark">${escapeHtml(offer.product_name)}</div>
                            <div class="text-secondary">${escapeHtml(offer.brand)} • ${escapeHtml(offer.model)}</div>
                        </td>
                        <td class="small">
                            <span class="badge text-white" style="background-color:${escapeHtml(offer.badge_color || "#0d6efd")}">
                                ${escapeHtml(offer.store_name)}
                            </span>
                            <div class="text-secondary mt-1">${offer.in_stock ? "In Stock" : "Out of Stock"}</div>
                        </td>
                        <td class="text-end small">
                            <div class="fw-bold text-primary">${formatPKR(offer.total_price)}</div>
                            <div class="text-secondary">${formatPKR(offer.price)} + ${Number(offer.delivery_fee) === 0 ? "Free" : formatPKR(offer.delivery_fee)}</div>
                        </td>
                        <td class="text-center text-nowrap">
                            <a href="${escapeHtml(offer.product_url)}" target="_blank" rel="noopener noreferrer"
                               class="btn btn-sm btn-outline-primary py-0 px-2" title="Open store link">
                                <i class="bi bi-box-arrow-up-right"></i>
                            </a>
                            <button type="button" class="btn btn-sm btn-outline-secondary py-0 px-2 edit-offer-btn"
                                    data-id="${offer.offer_id}" title="Edit">
                                <i class="bi bi-pencil"></i>
                            </button>
                            <button type="button" class="btn btn-sm btn-outline-danger py-0 px-2 delete-offer-btn"
                                    data-id="${offer.offer_id}" title="Delete">
                                <i class="bi bi-trash"></i>
                            </button>
                        </td>
                    </tr>
                `
                )
                .join("");

            savedBody.querySelectorAll(".edit-offer-btn").forEach((btn) => {
                btn.addEventListener("click", () => {
                    const selected = offersById.get(String(btn.getAttribute("data-id")));
                    if (selected) populateForm(selected);
                });
            });

            savedBody.querySelectorAll(".delete-offer-btn").forEach((btn) => {
                btn.addEventListener("click", async () => {
                    const id = btn.getAttribute("data-id");
                    if (!confirm("Delete this verified store offer?")) return;
                    try {
                        const delRes = await fetch(`/api/offers/${id}`, { method: "DELETE" });
                        const delData = await delRes.json();
                        if (!delRes.ok) throw new Error(delData.error || "Delete failed.");
                        showAlert("Verified offer deleted.", "success");
                        loadOffers();
                    } catch (err) {
                        showAlert(err.message);
                    }
                });
            });
        } catch (err) {
            savedBody.innerHTML = `<tr><td colspan="4" class="text-center text-danger py-3 small">${escapeHtml(err.message)}</td></tr>`;
        }
    }

    priceInput.addEventListener("input", updateTotalPreview);
    deliveryFeeInput.addEventListener("input", updateTotalPreview);
    resetBtn.addEventListener("click", () => {
        form.reset();
        document.getElementById("deliveryFee").value = "0";
        document.getElementById("inStock").checked = true;
        updateTotalPreview();
        alertBox.classList.add("d-none");
    });

    form.addEventListener("submit", async (e) => {
        e.preventDefault();
        alertBox.classList.add("d-none");

        const payload = {
            product_name: document.getElementById("productName").value.trim(),
            brand: document.getElementById("brand").value.trim(),
            model: document.getElementById("model").value.trim(),
            category: document.getElementById("category").value.trim(),
            store_slug: document.getElementById("storeSlug").value,
            product_title: document.getElementById("productTitle").value.trim(),
            price: priceInput.value,
            delivery_fee: deliveryFeeInput.value || 0,
            delivery_estimate: document.getElementById("deliveryEstimate").value.trim(),
            in_stock: document.getElementById("inStock").checked,
            product_url: document.getElementById("productUrl").value.trim(),
        };

        saveBtn.disabled = true;
        try {
            const res = await fetch("/api/offers", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(payload),
            });
            const data = await res.json();
            if (!res.ok) throw new Error(data.error || "Could not save verified price.");
            showAlert(data.message || "Verified price saved!", "success");
            loadOffers();
        } catch (err) {
            showAlert(err.message);
        } finally {
            saveBtn.disabled = false;
        }
    });

    // Pre-fill form when navigating from comparison results (?name=...&brand=...&model=...&category=...)
    const urlParams = new URLSearchParams(window.location.search);
    if (urlParams.get("name")) {
        document.getElementById("productName").value = urlParams.get("name");
        document.getElementById("brand").value = urlParams.get("brand") || "";
        document.getElementById("model").value = urlParams.get("model") || "";
        document.getElementById("category").value = urlParams.get("category") || "";
        showAlert("Product details pre-filled! Enter the real store price, delivery fee, and link below.", "info");
    }

    updateTotalPreview();
    loadOffers();
})();
