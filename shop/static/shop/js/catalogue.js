"use strict";

document.querySelectorAll("[data-card-variant]").forEach((select) => {
    const card = select.closest(".product-card");
    const image = card.querySelector(".product-card__image");
    const placeholder = card.querySelector(".product-card__placeholder");
    const favouriteForm = card.querySelector(".favourite-form");
    const thumbnails = card.querySelector(".product-card__thumbnails");
    const thumbnailButtons = card.querySelectorAll("[data-card-thumbnail]");

    const originalSource = image.getAttribute("src") || "";
    const originalAlt = image.alt;

    if (!select.value) {
        const firstVariant = Array.from(select.options).find(
            (option) => option.value && !option.disabled
        );

        if (firstVariant) {
            select.value = firstVariant.value;
        }
    }

    function updateCardImage() {
        const option = select.selectedOptions[0];

                // Open the selected colour from both the title and the main image.
        card.querySelectorAll(
            ".product-card__image-link, h2 a"
        ).forEach((link) => {
            const url = new URL(link.href);

            if (select.value) {
                url.searchParams.set("variant", select.value);
            } else {
                url.searchParams.delete("variant");
            }

            link.href = url.href;
        });

        if (favouriteForm) {
            const variantInput = favouriteForm.querySelector(
                '[name="variant_sku"]'
            );
            const favouriteButton = favouriteForm.querySelector("button");

            variantInput.value = select.value;

            favouriteButton.setAttribute(
                "aria-pressed",
                option?.dataset.favourite || "false"
            );

            favouriteButton.disabled = !select.value;
        }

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

        thumbnailButtons.forEach((button) => {
            button.setAttribute(
                "aria-pressed",
                String(button.dataset.sku === select.value)
            );
        });
    }

    thumbnailButtons.forEach((button) => {
        button.addEventListener("click", () => {
            if (card.getAttribute("aria-busy") === "true") {
                return;
            }

            select.value = button.dataset.sku;
            select.dispatchEvent(new Event("change", { bubbles: true }));
        });
    });

    // Replace the dropdown only when every colour has a thumbnail.
    const variantCount = Array.from(select.options).filter(
        (option) => option.value && !option.disabled
    ).length;

    if (thumbnails && thumbnailButtons.length === variantCount && variantCount > 0) {
        thumbnails.hidden = false;
        select.hidden = true;

        const label = card.querySelector(`label[for="${select.id}"]`);

        if (label) {
            label.hidden = true;
        }
    }

    select.addEventListener("change", updateCardImage);
    updateCardImage();
});