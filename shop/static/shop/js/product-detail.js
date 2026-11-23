"use strict";

(() => {
    const product = document.querySelector(".product-detail");

    if (!product) {
        return;
    }

    const variantLinks = product.querySelectorAll("[data-variant]");
    const productImage = product.querySelector("#product-image");
    const placeholder = product.querySelector("#product-placeholder");
    const optionName = product.querySelector("#selected-option");
    const stockMessage = product.querySelector("#product-stock");
    const variantInput = product.querySelector("#cart-variant");
    const quantityInput = product.querySelector("#cart-quantity");
    const addButton = product.querySelector("#add-to-cart");
    const favouriteForm = product.querySelector(".favourite-form");
    const gallery = product.querySelector(".product-gallery");
    const controls = gallery.querySelector(".product-gallery__controls");
    const position = product.querySelector("#gallery-position");

    // Django's json_script safely supplies all variant galleries in one payload.
    const galleries = JSON.parse(
        product.querySelector("#variant-galleries").textContent
    );

    let photos = [];
    let photoIndex = 0;
    let touchStart = null;

    function showPhoto(index) {
        const count = photos.length;

        // Wrap at either end so both arrows work consistently.
        photoIndex = count ? (index + count) % count : 0;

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
        position.textContent = count
            ? `Photo ${photoIndex + 1} of ${count}`
            : "";
    }

    function loadGallery(sku) {
        photos = galleries[sku] || [];

        // Each colour starts with its main product photo.
        showPhoto(0);
    }

    function selectVariant(link) {
        const { sku, name, favourite } = link.dataset;
        const stock = Number(link.dataset.stock);
        const isAvailable = stock > 0;
        const url = new URL(link.href);

                // Size changes preserve the current photo because all sizes share a gallery.
        if (product.dataset.variantType !== "size") {
            loadGallery(sku);
        }

        optionName.textContent = name;
        stockMessage.textContent = isAvailable
            ? "In stock"
            : "Out of stock";

        // Keep purchase and favourite submissions tied to the selected option.
        variantInput.value = sku;

                if (favouriteForm) {
            const usesSizes = product.dataset.variantType === "size";

            favouriteForm.querySelector(
                '[name="variant_sku"]'
            ).value = usesSizes ? "" : sku;

            favouriteForm.querySelector('[name="next"]').value =
                url.pathname + url.search;

            if (!usesSizes) {
                favouriteForm.querySelector("button").setAttribute(
                    "aria-pressed",
                    favourite || "false"
                );
            }
        }

        quantityInput.value = 1;
        quantityInput.max = isAvailable ? Math.min(stock, 99) : 1;
        quantityInput.disabled = !isAvailable;
        addButton.disabled = !isAvailable;

        variantLinks.forEach((variantLink) => {
            variantLink.setAttribute(
                "aria-current",
                String(variantLink === link)
            );
        });

        // Update the shareable URL without reloading or changing scroll position.
        window.history.replaceState(null, "", url.pathname + url.search);
    }

    variantLinks.forEach((link) => {
        link.addEventListener("click", (event) => {
            // Preserve the browser's open-in-new-tab shortcuts.
            if (
                event.ctrlKey ||
                event.metaKey ||
                event.shiftKey ||
                event.altKey ||
                event.button !== 0
            ) {
                return;
            }

            event.preventDefault();

            if (product.querySelector('[aria-busy="true"]')) {
                return;
            }

            selectVariant(link);
        });
    });

    controls.addEventListener("click", (event) => {
        const button = event.target.closest("[data-gallery-step]");

        if (button) {
            showPhoto(photoIndex + Number(button.dataset.galleryStep));
        }
    });

    gallery.addEventListener("keydown", (event) => {
        if (
            photos.length < 2 ||
            !["ArrowLeft", "ArrowRight"].includes(event.key)
        ) {
            return;
        }

        event.preventDefault();
        showPhoto(photoIndex + (event.key === "ArrowRight" ? 1 : -1));
    });

    // Track horizontal swipes while allowing normal vertical page scrolling.
    gallery.addEventListener("pointerdown", (event) => {
        if (
            event.pointerType !== "touch" ||
            !event.isPrimary ||
            event.target.closest("button")
        ) {
            return;
        }

        touchStart = {
            id: event.pointerId,
            x: event.clientX,
            y: event.clientY,
        };

        gallery.setPointerCapture(event.pointerId);
    });

    gallery.addEventListener("pointerup", (event) => {
        if (!touchStart || event.pointerId !== touchStart.id) {
            return;
        }

        const deltaX = event.clientX - touchStart.x;
        const deltaY = event.clientY - touchStart.y;

        touchStart = null;

        if (
            photos.length > 1 &&
            Math.abs(deltaX) > 50 &&
            Math.abs(deltaX) > Math.abs(deltaY)
        ) {
            showPhoto(photoIndex + (deltaX < 0 ? 1 : -1));
        }
    });

    gallery.addEventListener("pointercancel", () => {
        touchStart = null;
    });

    loadGallery(variantInput.value);
})();