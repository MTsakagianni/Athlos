"use strict";

const variantLinks = document.querySelectorAll("[data-variant]");
const productImage = document.querySelector("#product-image");
const placeholder = document.querySelector("#product-placeholder");
const colourName = document.querySelector("#selected-colour");
const stockMessage = document.querySelector("#product-stock");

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

        stockMessage.textContent = Number(link.dataset.stock) > 0
            ? "In stock"
            : "Out of stock";

        variantLinks.forEach((variantLink) => {
            variantLink.removeAttribute("aria-current");
        });

        link.setAttribute("aria-current", "true");

        // Keep the selected colour when refreshing or sharing the URL.
        window.history.replaceState(null, "", link.href);
    });
});