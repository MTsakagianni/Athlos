"use strict";

(() => {
    const product = document.querySelector(".product-detail");
    if (!product) return;

    const variantLinks = Array.from(product.querySelectorAll("[data-variant]"));
    const productImage = product.querySelector("#product-image");
    const placeholder = product.querySelector("#product-placeholder");
    const optionName = product.querySelector("#selected-option");
    const price = product.querySelector("#product-price");
    const stockMessage = product.querySelector("#product-stock");
    const variantInput = product.querySelector("#cart-variant");
    const quantityInput = product.querySelector("#cart-quantity");
    const addButton = product.querySelector("#add-to-cart");
    const favouriteForm = product.querySelector(".favourite-form");
    const gallery = product.querySelector(".product-gallery");
    const controls = gallery.querySelector(".product-gallery__controls");
    const position = product.querySelector("#gallery-position");
    const combinationControls = product.querySelector("[data-combination-controls]");
    const combinationFields = Array.from(
        product.querySelectorAll("[data-combination-field]")
    );
    const usesSizes = product.dataset.variantType === "size";
    const money = new Intl.NumberFormat("en-IE", {
        style: "currency",
        currency: "EUR",
    });

    // Django's json_script safely supplies all galleries in one payload.
    const galleries = JSON.parse(
        product.querySelector("#variant-galleries").textContent
    );
    let photos = [];
    let photoIndex = 0;
    let touchStart = null;

    function showPhoto(index) {
        const count = photos.length;
        photoIndex = count ? ((index % count) + count) % count : 0;
        const photo = photos[photoIndex];
        productImage.hidden = !photo;
        placeholder.hidden = Boolean(photo);
        if (photo) {
            productImage.src = photo.url;
            productImage.alt = photo.alt;
        } else {
            productImage.removeAttribute("src");
            productImage.alt = "";
        }
        controls.hidden = count < 2;
        position.textContent = count ? `Photo ${photoIndex + 1} of ${count}` : "";
    }

    function loadGallery(sku) {
        photos = galleries[sku] || [];
        showPhoto(0);
    }

    function syncCombinationFields(link) {
        combinationFields.forEach((field) => {
            field.value = link.dataset[field.dataset.combinationField];
        });
    }

    function selectVariant(link, updateUrl = true) {
        const { sku, name, favourite } = link.dataset;
        const stock = Number(link.dataset.stock);
        const isAvailable = stock > 0;
        const url = new URL(link.href);

        // All sizes share their gallery, so a size change preserves the photo.
        if (!usesSizes) loadGallery(sku);
        optionName.textContent = name;
        price.textContent = money.format(Number(link.dataset.price));
        stockMessage.textContent = isAvailable ? "In stock" : "Out of stock";
        variantInput.value = sku;
        syncCombinationFields(link);

        if (favouriteForm) {
            favouriteForm.querySelector('[name="variant_sku"]').value = usesSizes ? "" : sku;
            favouriteForm.querySelector('[name="next"]').value = url.pathname + url.search;
            const favouriteButton = favouriteForm.querySelector("button");
            favouriteButton.disabled = false;
            if (!usesSizes) {
                favouriteButton.setAttribute("aria-pressed", favourite || "false");
            }
        }

        quantityInput.value = 1;
        quantityInput.max = isAvailable ? Math.min(stock, 99) : 1;
        quantityInput.disabled = !isAvailable;
        addButton.disabled = !isAvailable;
        variantLinks.forEach((choice) => {
            choice.setAttribute("aria-current", String(choice === link));
        });
        if (updateUrl) {
            product.querySelector(".product-feedback")?.remove();
            window.history.replaceState(null, "", url.pathname + url.search);
        }
    }

    function selectedCombination() {
        return variantLinks.find((link) => combinationFields.every(
            (field) => link.dataset[field.dataset.combinationField] === field.value
        ));
    }

    function updateCombination() {
        if (product.querySelector('[aria-busy="true"]')) {
            const selected = variantLinks.find(
                (link) => link.dataset.sku === variantInput.value
            );
            if (selected) syncCombinationFields(selected);
            return;
        }

        const link = selectedCombination();
        if (link) {
            selectVariant(link);
            return;
        }

        // Never submit the previous SKU for a combination that does not exist.
        variantInput.value = "";
        quantityInput.disabled = true;
        addButton.disabled = true;
        optionName.textContent = "Combination unavailable";
        stockMessage.textContent = "This flavour and weight combination is unavailable.";
        price.textContent = "—";
        variantLinks.forEach((choice) => choice.setAttribute("aria-current", "false"));
        if (favouriteForm) {
            favouriteForm.querySelector('[name="variant_sku"]').value = "";
            favouriteForm.querySelector("button").disabled = true;
        }
    }

    variantLinks.forEach((link) => {
        link.addEventListener("click", (event) => {
            // Preserve the browser's open-in-new-tab shortcuts.
            if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || event.button !== 0) return;
            event.preventDefault();
            if (!product.querySelector('[aria-busy="true"]')) selectVariant(link);
        });
    });

    // Retained links also hold the favourite state updated by shop-actions.js.
    if (combinationControls && variantLinks.length) {
        combinationControls.classList.remove("d-none");
        product.querySelector("[data-combination-fallback]").classList.add("d-none");
        combinationFields.forEach((field) => field.addEventListener("change", updateCombination));
    }

    controls.addEventListener("click", (event) => {
        const button = event.target.closest("[data-gallery-step]");
        if (button) showPhoto(photoIndex + Number(button.dataset.galleryStep));
    });

    gallery.addEventListener("keydown", (event) => {
        if (photos.length < 2 || !["ArrowLeft", "ArrowRight"].includes(event.key)) return;
        event.preventDefault();
        showPhoto(photoIndex + (event.key === "ArrowRight" ? 1 : -1));
    });

    // Horizontal swipes leave normal vertical page scrolling available.
    gallery.addEventListener("pointerdown", (event) => {
        if (event.pointerType !== "touch" || !event.isPrimary || event.target.closest("button")) return;
        touchStart = { id: event.pointerId, x: event.clientX, y: event.clientY };
        gallery.setPointerCapture(event.pointerId);
    });
    gallery.addEventListener("pointerup", (event) => {
        if (!touchStart || event.pointerId !== touchStart.id) return;
        const deltaX = event.clientX - touchStart.x;
        const deltaY = event.clientY - touchStart.y;
        touchStart = null;
        if (photos.length > 1 && Math.abs(deltaX) > 50 && Math.abs(deltaX) > Math.abs(deltaY)) {
            showPhoto(photoIndex + (deltaX < 0 ? 1 : -1));
        }
    });
    gallery.addEventListener("pointercancel", () => { touchStart = null; });

    // Restore both selectors from the server-selected SKU after browser form restoration.
    const initialVariant = variantLinks.find((link) => link.dataset.sku === variantInput.value);
    if (initialVariant) {
        selectVariant(initialVariant, false);
    }
    if (!initialVariant || usesSizes) loadGallery(variantInput.value);
})();
document.addEventListener("DOMContentLoaded", () => {
    const photo = document.querySelector("#product-image");
    const dialog = document.querySelector("#shop-photo-preview");
    const preview = dialog?.querySelector("#shop-photo-preview-image");

    if (!photo || !preview || !window.bootstrap?.Modal) return;

    photo.tabIndex = 0;
    photo.setAttribute("role", "button");
    photo.style.cursor = "zoom-in";

    function openPreview() {
        const source = photo.currentSrc || photo.getAttribute("src");
        if (photo.hidden || !source) return;

        preview.src = source;
        preview.alt = photo.alt;
        bootstrap.Modal.getOrCreateInstance(dialog).show(photo);
    }

    photo.addEventListener("click", openPreview);
    photo.addEventListener("keydown", (event) => {
        if (event.key !== "Enter" && event.key !== " ") return;

        event.preventDefault();
        openPreview();
    });

    dialog.addEventListener("hidden.bs.modal", () => {
        if (!photo.hidden) photo.focus();
    });
});