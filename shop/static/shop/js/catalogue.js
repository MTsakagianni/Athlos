"use strict";

document.querySelectorAll("[data-card-variant]").forEach((select) => {
    const card = select.closest(".product-card");
    const image = card.querySelector(".product-card__image");
    const placeholder = card.querySelector(".product-card__placeholder");

    const originalSource = image.getAttribute("src") || "";
    const originalAlt = image.alt;

    function updateCardImage() {
        const option = select.selectedOptions[0];

                const favouriteForm = card.querySelector(".favourite-form");

        favouriteForm.querySelector(
            '[name="variant_sku"]'
        ).value = select.value;

        favouriteForm.querySelector("button").setAttribute(
            "aria-pressed",
            option?.dataset.favourite || "false"
        );

        // A product with colours needs a colour selection first.
        favouriteForm.querySelector("button").disabled = !select.value;

        const imageUrl = option?.dataset.image || originalSource;
        const imageAlt = option?.dataset.alt || originalAlt;

        if (imageUrl) {
            image.src = imageUrl;
            image.alt = imageAlt;
            image.hidden = false;

            if (placeholder) {
                placeholder.hidden = true;
            }
        } else {
            image.hidden = true;
            image.removeAttribute("src");

            if (placeholder) {
                placeholder.hidden = false;
            }
        }
    }

    select.addEventListener("change", updateCardImage);

    // Also handle a selection restored by the browser.
    updateCardImage();
});