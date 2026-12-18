(() => {
    const ALLOWED_EXTENSIONS = new Set(["jpg", "jpeg", "png", "webp"]);
    const MAX_FILE_BYTES = 5 * 1024 * 1024;

    const form = document.getElementById("compareForm");
    const dropZone = document.getElementById("dropZone");
    const imageInput = document.getElementById("imageInput");
    const dropZoneEmpty = document.getElementById("dropZoneEmpty");
    const imagePreviewBox = document.getElementById("imagePreviewBox");
    const imagePreview = document.getElementById("imagePreview");
    const fileNameLabel = document.getElementById("fileNameLabel");
    const clearImageBtn = document.getElementById("clearImageBtn");
    const demoProductIdInput = document.getElementById("demoProductId");
    const hintInput = document.getElementById("hintInput");
    const formErrorAlert = document.getElementById("formErrorAlert");

    const searchBtn = document.getElementById("searchBtn");
    const searchBtnText = document.getElementById("searchBtnText");
    const searchBtnSpinner = document.getElementById("searchBtnSpinner");

    const emptyResultsState = document.getElementById("emptyResultsState");
    const loadingState = document.getElementById("loadingState");
    const resultsContainer = document.getElementById("resultsContainer");

    const demoButtons = document.querySelectorAll(".demo-sample-btn");
    const offersGrid = document.getElementById("offersGrid");
    const offersTableWrapper = document.getElementById("offersTableWrapper");
    const offersTableBody = document.getElementById("offersTableBody");
    const offersCountLabel = document.getElementById("offersCountLabel");
    const freeDeliveryFilter = document.getElementById("freeDeliveryFilter");
    const offerSortSelect = document.getElementById("offerSortSelect");
    const cardsViewBtn = document.getElementById("cardsViewBtn");
    const tableViewBtn = document.getElementById("tableViewBtn");

    const historyProductSelect = document.getElementById("historyProductSelect");
    const historySourceBadge = document.getElementById("historySourceBadge");
    const historyStatusMessage = document.getElementById("historyStatusMessage");
    const priceHistoryTableBody = document.getElementById("priceHistoryTableBody");
    const priceHistoryCanvas = document.getElementById("priceHistoryChart");
    const chartFallbackNotice = document.getElementById("chartFallbackNotice");

    let loadingTimer = null;
    let currentOffers = [];
    let currentViewMode = "cards";
    let priceHistoryChartInstance = null;

    function formatPKR(amount) {
        const value = Number(amount || 0);
        return "Rs. " + value.toLocaleString("en-PK", { maximumFractionDigits: 0 });
    }

    function escapeHtml(value) {
        const div = document.createElement("div");
        div.textContent = value == null ? "" : String(value);
        return div.innerHTML;
    }

    function showError(message) {
        formErrorAlert.textContent = message;
        formErrorAlert.classList.remove("d-none");
    }

    function clearError() {
        formErrorAlert.textContent = "";
        formErrorAlert.classList.add("d-none");
    }

    function validateClientFile(file) {
        if (!file) return "Please select an image file.";
        const parts = file.name.split(".");
        const ext = parts.length > 1 ? parts.pop().toLowerCase() : "";
        if (!ALLOWED_EXTENSIONS.has(ext)) {
            return "Unsupported format. Please upload a JPG, JPEG, PNG, or WEBP image.";
        }
        if (file.size === 0) {
            return "The selected file is empty.";
        }
        if (file.size > MAX_FILE_BYTES) {
            return "File is too large. Maximum allowed size is 5 MB.";
        }
        return null;
    }

    function setSelectedFile(file) {
        clearError();
        const err = validateClientFile(file);
        if (err) {
            showError(err);
            resetFileInput();
            return;
        }

        demoProductIdInput.value = "";
        demoButtons.forEach((btn) => btn.classList.remove("active"));

        const reader = new FileReader();
        reader.onload = (event) => {
            imagePreview.src = event.target.result;
            fileNameLabel.textContent = `${file.name} (${Math.round(file.size / 1024)} KB)`;
            dropZoneEmpty.classList.add("d-none");
            imagePreviewBox.classList.remove("d-none");
        };
        reader.readAsDataURL(file);
    }

    function resetFileInput() {
        imageInput.value = "";
        imagePreview.src = "";
        fileNameLabel.textContent = "";
        imagePreviewBox.classList.add("d-none");
        dropZoneEmpty.classList.remove("d-none");
    }

    function startLoadingAnimation() {
        emptyResultsState.classList.add("d-none");
        resultsContainer.classList.add("d-none");
        loadingState.classList.remove("d-none");

        searchBtn.disabled = true;
        searchBtnText.classList.add("d-none");
        searchBtnSpinner.classList.remove("d-none");

        const steps = Array.from(document.querySelectorAll("#loadingSteps li"));
        let current = 0;

        const renderStep = () => {
            steps.forEach((li, idx) => {
                const icon = li.querySelector("i");
                li.classList.remove("text-primary", "fw-medium", "text-success", "text-secondary");
                if (idx < current) {
                    li.classList.add("text-success");
                    icon.className = "bi bi-check-circle-fill";
                } else if (idx === current) {
                    li.classList.add("text-primary", "fw-medium");
                    icon.className = "bi bi-hourglass-split";
                } else {
                    li.classList.add("text-secondary");
                    icon.className = "bi bi-circle";
                }
            });
        };

        renderStep();
        clearInterval(loadingTimer);
        loadingTimer = setInterval(() => {
            if (current < steps.length - 1) {
                current += 1;
                renderStep();
            }
        }, 420);
    }

    function stopLoadingAnimation() {
        clearInterval(loadingTimer);
        searchBtn.disabled = false;
        searchBtnSpinner.classList.add("d-none");
        searchBtnText.classList.remove("d-none");
    }

    function renderResults(payload) {
        const comp = payload.comparison;
        const product = comp.product;

        loadingState.classList.add("d-none");
        emptyResultsState.classList.add("d-none");
        resultsContainer.classList.remove("d-none");

        // Recognition header
        const recBadge = document.getElementById("recognitionBadge");
        const domainMap = {
            mobile_phone: { label: "Mobile Phone", cls: "bg-primary text-white" },
            tech: { label: "Tech & Electronics", cls: "bg-info-subtle text-info-emphasis" },
            other: { label: "Outside Tech Scope", cls: "bg-warning-subtle text-warning-emphasis" },
        };
        const domainMeta = domainMap[product.domain] || domainMap.tech;
        const confLevel = (product.match_confidence || "medium").toLowerCase();
        const confCls = confLevel === "high"
            ? "bg-success-subtle text-success"
            : confLevel === "low"
                ? "bg-danger-subtle text-danger"
                : "bg-warning-subtle text-warning-emphasis";

        const unbrandedTag = product.is_branded === false
            ? ' <span class="badge rounded-pill bg-secondary-subtle text-secondary ms-1">Unbranded / Generic</span>'
            : "";
        if (product.recognition_mode === "gemini") {
            recBadge.className = "badge rounded-pill bg-success-subtle text-success mb-2";
            recBadge.innerHTML = `<i class="bi bi-stars me-1"></i> Gemini AI • <span class="badge ${domainMeta.cls} ms-1">${escapeHtml(domainMeta.label)}</span> <span class="badge ${confCls} ms-1">${escapeHtml(confLevel.toUpperCase())}</span>`;
        } else {
            recBadge.className = "badge rounded-pill bg-primary-subtle text-primary mb-2";
            recBadge.innerHTML = `<i class="bi bi-cpu me-1"></i> Demo Recognition • <span class="badge ${domainMeta.cls} ms-1">${escapeHtml(domainMeta.label)}</span>`;
        }

        document.getElementById("resultProductName").innerHTML = escapeHtml(product.product_name) + unbrandedTag;
        document.getElementById("resultConfidenceNote").textContent = product.confidence_note;
        document.getElementById("resultCategoryBadge").textContent = product.category;
        document.getElementById("resultBrand").textContent = product.brand;
        document.getElementById("resultModel").textContent = product.model;
        const variantEl = document.getElementById("resultVariant");
        if (variantEl) variantEl.textContent = product.variant || "Not visible";
        document.getElementById("resultStoresChecked").textContent = `${comp.offers.length} / ${comp.total_stores_checked} Stores`;

        // Direct live store search links (works for itel, toys, electronics, unbranded, and any item)
        const linksBox = document.getElementById("storeSearchLinksBox");
        if (linksBox) {
            const links = Array.isArray(comp.store_search_links) ? comp.store_search_links : [];
            linksBox.innerHTML = links
                .map(
                    (item) => `
                    <a href="${escapeHtml(item.search_url)}" target="_blank" rel="noopener noreferrer"
                       class="btn btn-sm btn-outline-primary rounded-pill">
                        Search ${escapeHtml(item.store_name)} <i class="bi bi-box-arrow-up-right ms-1"></i>
                    </a>`
                )
                .join("");
        }

        // Pre-fill Manage Prices button with recognized product metadata
        const saveProductBtn = document.getElementById("saveProductBtn");
        if (saveProductBtn) {
            const params = new URLSearchParams({
                name: product.product_name || "",
                brand: product.brand || "",
                model: product.model || "",
                category: product.category || "",
            });
            saveProductBtn.href = `/manage?${params.toString()}`;
        }

        // Specifications
        const specsContainer = document.getElementById("resultSpecs");
        specsContainer.innerHTML = "";
        const specsEntries = Object.entries(product.specifications || {});
        if (specsEntries.length === 0) {
            specsContainer.innerHTML = '<div class="col-12 small text-secondary">No specifications extracted.</div>';
        } else {
            specsEntries.forEach(([key, val]) => {
                const col = document.createElement("div");
                col.className = "col-sm-6";
                col.innerHTML = `
                    <div class="p-2 rounded-3 bg-light border small h-100">
                        <span class="text-secondary">${escapeHtml(key)}:</span>
                        <span class="fw-semibold text-dark">${escapeHtml(val)}</span>
                    </div>
                `;
                specsContainer.appendChild(col);
            });
        }

        // Demo notice
        const demoBanner = document.getElementById("demoNoticeBanner");
        const demoNoticeText = document.getElementById("demoNoticeText");
        if (comp.is_demo_data) {
            demoNoticeText.textContent = comp.notice;
            demoBanner.classList.remove("d-none");
        } else {
            demoBanner.classList.add("d-none");
        }

        // Best price highlight banner
        const bestBanner = document.getElementById("bestPriceBanner");
        if (comp.best_offer) {
            const best = comp.best_offer;
            document.getElementById("bestStoreTitle").textContent = `${best.store_name} — ${best.product_title}`;
            document.getElementById("bestTotalPrice").textContent = formatPKR(best.total_price);
            document.getElementById("bestStoreLink").href = best.product_url;

            const savings = Number(comp.savings_vs_highest || 0);
            document.getElementById("bestSavingsText").textContent =
                savings > 0
                    ? `Saves ${formatPKR(savings)} compared to the highest listed total price.`
                    : "Lowest total landed price across available stores.";
            bestBanner.classList.remove("d-none");
        } else {
            bestBanner.classList.add("d-none");
        }

        // Store offers for interactive filtering, sorting, and cards/table toggle
        currentOffers = Array.isArray(comp.offers) ? comp.offers.slice() : [];
        renderOffers();

        // Sync Price History section to matched demo product when available
        if (product.matched_demo_id && historyProductSelect) {
            const hasOption = Array.from(historyProductSelect.options).some(
                (opt) => opt.value === product.matched_demo_id
            );
            if (hasOption) {
                historyProductSelect.value = product.matched_demo_id;
                loadPriceHistory(product.matched_demo_id);
            }
        }

        // Adapter errors (if live mode has unconfigured stores)
        const errBox = document.getElementById("adapterErrorsBox");
        if (comp.adapter_errors && comp.adapter_errors.length > 0) {
            errBox.innerHTML = comp.adapter_errors
                .map(
                    (item) => `
                    <div class="alert alert-secondary small py-2 mb-2">
                        <strong>${escapeHtml(item.store)}:</strong> ${escapeHtml(item.error)}
                    </div>`
                )
                .join("");
            errBox.classList.remove("d-none");
        } else {
            errBox.innerHTML = "";
            errBox.classList.add("d-none");
        }
    }

    async function submitComparison(formData) {
        clearError();
        startLoadingAnimation();
        try {
            const response = await fetch("/api/compare", {
                method: "POST",
                body: formData,
            });
            const data = await response.json();
            if (!response.ok) {
                const detail = data.details ? ` (${data.details})` : "";
                throw new Error((data.error || "Comparison request failed.") + detail);
            }
            renderResults(data);
        } catch (err) {
            loadingState.classList.add("d-none");
            emptyResultsState.classList.remove("d-none");
            showError(err.message || "Unable to process comparison request.");
        } finally {
            stopLoadingAnimation();
        }
    }

    // Dropzone click & keyboard
    dropZone.addEventListener("click", (e) => {
        if (e.target.closest("#clearImageBtn")) return;
        imageInput.click();
    });

    dropZone.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") {
            e.preventDefault();
            imageInput.click();
        }
    });

    imageInput.addEventListener("change", () => {
        if (imageInput.files && imageInput.files[0]) {
            setSelectedFile(imageInput.files[0]);
        }
    });

    // Drag & drop handlers
    ["dragenter", "dragover"].forEach((evt) => {
        dropZone.addEventListener(evt, (e) => {
            e.preventDefault();
            dropZone.classList.add("drag-over");
        });
    });

    ["dragleave", "drop"].forEach((evt) => {
        dropZone.addEventListener(evt, (e) => {
            e.preventDefault();
            dropZone.classList.remove("drag-over");
        });
    });

    dropZone.addEventListener("drop", (e) => {
        const files = e.dataTransfer && e.dataTransfer.files;
        if (files && files[0]) {
            const dt = new DataTransfer();
            dt.items.add(files[0]);
            imageInput.files = dt.files;
            setSelectedFile(files[0]);
        }
    });

    clearImageBtn.addEventListener("click", (e) => {
        e.stopPropagation();
        resetFileInput();
        clearError();
    });

    // Quick demo preset buttons
    demoButtons.forEach((btn) => {
        btn.addEventListener("click", () => {
            resetFileInput();
            demoButtons.forEach((b) => b.classList.remove("active"));
            btn.classList.add("active");
            const demoId = btn.getAttribute("data-demo-id");
            demoProductIdInput.value = demoId;
            hintInput.value = btn.getAttribute("data-demo-name") || "";

            const fd = new FormData();
            fd.append("demo_product_id", demoId);
            submitComparison(fd);
        });
    });

        // Form submission
    form.addEventListener("submit", (e) => {
        e.preventDefault();
        const file = imageInput.files && imageInput.files[0];
        const demoId = demoProductIdInput.value.trim();

        if (!file && !demoId) {
            showError("Please upload a JPG, JPEG, PNG, or WEBP product image, or choose a demo sample.");
            return;
        }

        const fd = new FormData();
        const productName = hintInput.value.trim();

        if (file && !productName) {
            showError("Please enter the Product Name (required) so we can verify the exact model and generate the best results.");
            hintInput.focus();
            return;
        }

        if (file) {
            const err = validateClientFile(file);
            if (err) {
                showError(err);
                return;
            }
            fd.append("image", file);
        }
        if (demoId) {
            fd.append("demo_product_id", demoId);
        }
        if (productName) {
            fd.append("hint", productName);
        }

        submitComparison(fd);
    });

    function getFilteredAndSortedOffers() {
        let list = currentOffers.slice();
        if (freeDeliveryFilter && freeDeliveryFilter.checked) {
            list = list.filter((offer) => Number(offer.delivery_fee || 0) === 0);
        }
        const sortBy = offerSortSelect ? offerSortSelect.value : "total_asc";
        list.sort((a, b) => {
            if (sortBy === "price_asc") return Number(a.price) - Number(b.price);
            if (sortBy === "delivery_asc") return Number(a.delivery_fee) - Number(b.delivery_fee);
            if (sortBy === "store_asc") return String(a.store_name).localeCompare(String(b.store_name));
            return Number(a.total_price) - Number(b.total_price);
        });
        return list;
    }

    function renderOffers() {
        const filtered = getFilteredAndSortedOffers();
        if (offersCountLabel) {
            offersCountLabel.textContent = `Showing ${filtered.length} of ${currentOffers.length} stores`;
        }

        offersGrid.innerHTML = "";
        offersTableBody.innerHTML = "";

        if (!filtered.length) {
            const msg = currentOffers.length
                ? "No stores match the selected filter. Try turning off Free Delivery only."
                : "No matching store offers were returned for this product.";
            offersGrid.innerHTML = `<div class="col-12"><div class="alert alert-warning rounded-4 mb-0">${escapeHtml(msg)}</div></div>`;
            offersTableBody.innerHTML = `<tr><td colspan="6" class="text-center text-secondary py-3 small">${escapeHtml(msg)}</td></tr>`;
        } else {
            filtered.forEach((offer) => {
                const isBest = Boolean(offer.is_best_price);
                const deliveryLabel = Number(offer.delivery_fee) === 0 ? "Free" : formatPKR(offer.delivery_fee);

                // Card view item
                const col = document.createElement("div");
                col.className = "col-md-6";
                col.innerHTML = `
                    <div class="card rounded-4 h-100 shadow-sm offer-card ${isBest ? "offer-card-best" : ""}">
                        <div class="card-body p-3 d-flex flex-column">
                            <div class="d-flex justify-content-between align-items-start gap-2 mb-2">
                                <div class="d-flex align-items-center gap-2">
                                    <span class="store-avatar" style="background-color: ${escapeHtml(offer.badge_color || "#0d6efd")}">
                                        ${escapeHtml(offer.store_name.charAt(0))}
                                    </span>
                                    <div>
                                        <div class="fw-bold text-dark">${escapeHtml(offer.store_name)}</div>
                                        <div class="small text-secondary">${escapeHtml(offer.delivery_estimate)}</div>
                                    </div>
                                </div>
                                <div class="text-end">
                                    ${isBest ? '<span class="badge bg-primary mb-1 d-block"><i class="bi bi-trophy-fill me-1"></i>Best Price</span>' : ""}
                                    ${offer.is_demo ? '<span class="badge bg-warning-subtle text-warning-emphasis border border-warning-subtle">DEMO DATA</span>' : ""}
                                </div>
                            </div>

                            <p class="small fw-medium text-dark mb-3">${escapeHtml(offer.product_title)}</p>

                            <div class="mt-auto">
                                <div class="bg-light rounded-3 p-2 px-3 mb-3 small">
                                    <div class="d-flex justify-content-between mb-1">
                                        <span class="text-secondary">Product Price</span>
                                        <span class="fw-semibold text-dark">${formatPKR(offer.price)}</span>
                                    </div>
                                    <div class="d-flex justify-content-between mb-1">
                                        <span class="text-secondary">Delivery Charges</span>
                                        <span class="fw-semibold ${Number(offer.delivery_fee) === 0 ? "text-success" : "text-dark"}">${deliveryLabel === "Free" ? "Free Delivery" : deliveryLabel}</span>
                                    </div>
                                    <div class="d-flex justify-content-between pt-1 border-top">
                                        <span class="fw-bold text-dark">Total Price</span>
                                        <span class="fw-bold ${isBest ? "text-primary fs-6" : "text-dark"}">${formatPKR(offer.total_price)}</span>
                                    </div>
                                </div>

                                <a href="${escapeHtml(offer.product_url)}" target="_blank" rel="noopener noreferrer"
                                   class="btn ${isBest ? "btn-primary" : "btn-outline-primary"} btn-sm w-100 fw-semibold">
                                    Visit ${escapeHtml(offer.store_name)} <i class="bi bi-box-arrow-up-right ms-1"></i>
                                </a>
                            </div>
                        </div>
                    </div>
                `;
                offersGrid.appendChild(col);

                // Table view row
                const tr = document.createElement("tr");
                if (isBest) tr.className = "best-offer-row";
                tr.innerHTML = `
                    <td>
                        <div class="d-flex align-items-center gap-2">
                            <span class="store-avatar" style="width:30px;height:30px;font-size:0.8rem;background-color:${escapeHtml(offer.badge_color || "#0d6efd")}">
                                ${escapeHtml(offer.store_name.charAt(0))}
                            </span>
                            <div>
                                <div class="fw-bold small text-dark">${escapeHtml(offer.store_name)}</div>
                                ${isBest ? '<span class="badge bg-primary" style="font-size:0.65rem;">Best Price</span>' : ""}
                            </div>
                        </div>
                    </td>
                    <td class="small">
                        <div class="fw-medium text-dark">${escapeHtml(offer.product_title)}</div>
                        <div class="text-secondary">${escapeHtml(offer.delivery_estimate)} ${offer.is_demo ? '<span class="badge bg-warning-subtle text-warning-emphasis ms-1">DEMO</span>' : ""}</div>
                    </td>
                    <td class="text-end small fw-semibold text-dark">${formatPKR(offer.price)}</td>
                    <td class="text-end small fw-semibold ${Number(offer.delivery_fee) === 0 ? "text-success" : "text-secondary"}">${deliveryLabel}</td>
                    <td class="text-end fw-bold ${isBest ? "text-primary" : "text-dark"}">${formatPKR(offer.total_price)}</td>
                    <td class="text-center">
                        <a href="${escapeHtml(offer.product_url)}" target="_blank" rel="noopener noreferrer"
                           class="btn ${isBest ? "btn-primary" : "btn-outline-primary"} btn-sm py-1 px-2">
                            Open <i class="bi bi-box-arrow-up-right ms-1"></i>
                        </a>
                    </td>
                `;
                offersTableBody.appendChild(tr);
            });
        }

        if (currentViewMode === "table") {
            offersGrid.classList.add("d-none");
            offersTableWrapper.classList.remove("d-none");
        } else {
            offersTableWrapper.classList.add("d-none");
            offersGrid.classList.remove("d-none");
        }
    }

    function setViewMode(mode) {
        currentViewMode = mode;
        if (mode === "table") {
            tableViewBtn.classList.add("btn-primary", "active");
            tableViewBtn.classList.remove("btn-outline-primary");
            cardsViewBtn.classList.add("btn-outline-primary");
            cardsViewBtn.classList.remove("btn-primary", "active");
        } else {
            cardsViewBtn.classList.add("btn-primary", "active");
            cardsViewBtn.classList.remove("btn-outline-primary");
            tableViewBtn.classList.add("btn-outline-primary");
            tableViewBtn.classList.remove("btn-primary", "active");
        }
        renderOffers();
    }

    if (freeDeliveryFilter) freeDeliveryFilter.addEventListener("change", renderOffers);
    if (offerSortSelect) offerSortSelect.addEventListener("change", renderOffers);
    if (cardsViewBtn) cardsViewBtn.addEventListener("click", () => setViewMode("cards"));
    if (tableViewBtn) tableViewBtn.addEventListener("click", () => setViewMode("table"));

    async function loadPriceHistory(productId) {
        if (!priceHistoryTableBody) return;
        const query = productId ? `?product_id=${encodeURIComponent(productId)}&limit=15` : "?limit=15";
        try {
            const response = await fetch(`/api/history${query}`);
            const data = await response.json();
            if (!response.ok) throw new Error(data.error || "Unable to load price history.");

            if (historySourceBadge) {
                if (data.is_demo_data) {
                    historySourceBadge.className = "badge bg-warning-subtle text-warning-emphasis border border-warning-subtle";
                    historySourceBadge.textContent = "DEMO HISTORY";
                } else {
                    historySourceBadge.className = "badge bg-success-subtle text-success border border-success-subtle";
                    historySourceBadge.textContent = "SUPABASE LIVE";
                }
            }

            if (historyStatusMessage && data.message) {
                historyStatusMessage.textContent = data.message;
            }

            const records = Array.isArray(data.records) ? data.records : [];
            if (!records.length) {
                priceHistoryTableBody.innerHTML = '<tr><td colspan="6" class="text-center text-secondary py-3 small">No price history records found yet.</td></tr>';
            } else {
                priceHistoryTableBody.innerHTML = records
                    .map((row) => {
                        const dateStr = row.recorded_at
                            ? new Date(row.recorded_at).toLocaleDateString("en-PK", { day: "2-digit", month: "short", year: "numeric" })
                            : "—";
                        const storeName = row.store_name || (row.stores && row.stores.name) || "Store";
                        const isDemo = Boolean(row.is_demo);
                        const delivery = Number(row.delivery_fee || 0);
                        return `
                            <tr>
                                <td class="small text-secondary">${escapeHtml(dateStr)}</td>
                                <td class="small fw-semibold text-dark">${escapeHtml(storeName)}</td>
                                <td class="text-end small">${formatPKR(row.price)}</td>
                                <td class="text-end small ${delivery === 0 ? "text-success fw-semibold" : "text-secondary"}">${delivery === 0 ? "Free" : formatPKR(delivery)}</td>
                                <td class="text-end small fw-bold text-primary">${formatPKR(row.total_price)}</td>
                                <td class="text-center">
                                    <span class="badge ${isDemo ? "bg-warning-subtle text-warning-emphasis" : "bg-success-subtle text-success"}">${isDemo ? "DEMO" : "LIVE"}</span>
                                </td>
                            </tr>
                        `;
                    })
                    .join("");
            }

            // Render Chart.js trend lines if available
            const series = Array.isArray(data.series) ? data.series : [];
            if (typeof Chart === "undefined" || !priceHistoryCanvas || !series.length) {
                if (chartFallbackNotice && typeof Chart === "undefined") {
                    priceHistoryCanvas.classList.add("d-none");
                    chartFallbackNotice.classList.remove("d-none");
                }
                return;
            }

            priceHistoryCanvas.classList.remove("d-none");
            if (chartFallbackNotice) chartFallbackNotice.classList.add("d-none");

            const labels = series[0].points.map((pt) => pt.date);
            const datasets = series.slice(0, 5).map((item) => ({
                label: item.store_name,
                data: item.points.map((pt) => pt.total_price),
                borderColor: item.color || "#0d6efd",
                backgroundColor: item.color || "#0d6efd",
                borderWidth: 2.5,
                tension: 0.3,
                pointRadius: 3.5,
                fill: false,
            }));

            if (priceHistoryChartInstance) {
                priceHistoryChartInstance.destroy();
            }

            priceHistoryChartInstance = new Chart(priceHistoryCanvas.getContext("2d"), {
                type: "line",
                data: { labels, datasets },
                options: {
                    responsive: true,
                    interaction: { mode: "index", intersect: false },
                    plugins: {
                        legend: { position: "bottom" },
                        tooltip: {
                            callbacks: {
                                label: (ctx) => `${ctx.dataset.label}: ${formatPKR(ctx.parsed.y)}`,
                            },
                        },
                    },
                    scales: {
                        y: {
                            ticks: {
                                callback: (val) => formatPKR(val),
                            },
                            grid: { color: "rgba(13, 110, 253, 0.08)" },
                        },
                        x: {
                            grid: { display: false },
                        },
                    },
                },
            });
        } catch (err) {
            priceHistoryTableBody.innerHTML = `<tr><td colspan="6" class="text-center text-danger py-3 small">${escapeHtml(err.message)}</td></tr>`;
        }
    }

    if (historyProductSelect) {
        historyProductSelect.addEventListener("change", () => {
            loadPriceHistory(historyProductSelect.value);
        });
        loadPriceHistory(historyProductSelect.value);
    }
})();
