"use strict";

const variantLinks = document.querySelectorAll("[data-variant]");
const productImage = document.querySelector("#product-image");
const placeholder = document.querySelector("#product-placeholder");
const colourName = document.querySelector("#selected-colour");
const stockMessage = document.querySelector("#product-stock");

const variantInput = document.querySelector("#cart-variant");
const quantityInput = document.querySelector("#cart-quantity");
const addButton = document.querySelector("#add-to-cart");

variantLinks.forEach((link) => {
    link.addEventListener("click", (event) => {
        // Preserve opening links in another tab or window.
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

        // Clear the previous addition message when changing colour.
        document.querySelector(".product-feedback")?.remove();

        // Start each colour selection with one unit.
        quantityInput.value = 1;

        const imageUrl = link.dataset.image || link.dataset.fallbackImage;
        const imageAlt = link.dataset.image
            ? link.dataset.alt
            : link.dataset.fallbackAlt;

        if (imageUrl) {
            productImage.src = imageUrl;
            productImage.alt = imageAlt;
            productImage.hidden = false;
            placeholder.hidden = true;
        } else {
            productImage.hidden = true;
            productImage.removeAttribute("src");
            placeholder.hidden = false;
        }

        colourName.textContent = link.dataset.name;

        const stock = Number(link.dataset.stock);
        const isAvailable = stock > 0;

        stockMessage.textContent = isAvailable
            ? "In stock"
            : "Out of stock";

        // Send the currently selected colour with the purchase form.
        variantInput.value = link.dataset.sku;

                const favouriteForm = document.querySelector(
            ".product-purchase-row .favourite-form"
        );

        if (favouriteForm) {
            favouriteForm.querySelector(
                '[name="variant_sku"]'
            ).value = link.dataset.sku;

            favouriteForm.querySelector(
                '[name="next"]'
            ).value = new URL(link.href).pathname + new URL(link.href).search;

            favouriteForm.querySelector("button").setAttribute(
                "aria-pressed",
                link.dataset.favourite
            );
        }

        quantityInput.disabled = !isAvailable;
        addButton.disabled = !isAvailable;

        const maximumQuantity = isAvailable ? Math.min(stock, 99) : 1;
        quantityInput.max = maximumQuantity;

        const currentQuantity = Number(quantityInput.value);

        if (
            !Number.isInteger(currentQuantity) ||
            currentQuantity < 1 ||
            currentQuantity > maximumQuantity
        ) {
            quantityInput.value = 1;
        }

        variantLinks.forEach((variantLink) => {
            variantLink.removeAttribute("aria-current");
        });

        link.setAttribute("aria-current", "true");

        // Keep the selected colour when refreshing or sharing the URL.
        window.history.replaceState(null, "", link.href);
    });
});