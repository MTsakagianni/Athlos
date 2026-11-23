"use strict";

document.querySelectorAll("[data-card-variant]").forEach((select) => {
    const card = select.closest(".product-card");
    const image = card.querySelector(".product-card__image");
    const placeholder = card.querySelector(".product-card__placeholder");
    const favouriteForm = card.querySelector(".favourite-form");
    const optionGroup = card.querySelector("[data-card-options]");
    const choiceButtons = card.querySelectorAll("[data-card-choice]");
    const purchaseForm = select.closest("form");
    const cartButton = card.querySelector(
        `.action-icon-button--cart[form="${purchaseForm.id}"]`
    );
    const usesSizes = select.dataset.variantType === "size";

    const originalSource = image.getAttribute("src") || "";
    const originalAlt = image.alt;
    const availableOptions = Array.from(select.options).filter(
        (option) => option.value && !option.disabled
    );

    // Colours start with a visible variant; sizes require an explicit choice.
    if (!usesSizes && !select.value && availableOptions.length) {
        select.value = availableOptions[0].value;
    }

    function updateSelection() {
        const option = select.selectedOptions[0];
        const hasSelection = Boolean(select.value);

        // Both links must open the same option used by the purchase form.
        card.querySelectorAll(
            ".product-card__image-link, h2 a"
        ).forEach((link) => {
            const url = new URL(link.href);

            if (hasSelection) {
                url.searchParams.set("variant", select.value);
            } else {
                url.searchParams.delete("variant");
            }

            link.href = url.href;
        });

        if (favouriteForm) {
            const button = favouriteForm.querySelector("button");

            favouriteForm.querySelector(
                '[name="variant_sku"]'
            ).value = usesSizes ? "" : select.value;

            // Size changes leave the product-level heart unchanged.
            if (!usesSizes) {
                button.setAttribute(
                    "aria-pressed",
                    option?.dataset.favourite || "false"
                );
            }

            button.disabled = !usesSizes && !hasSelection;
        }

        if (cartButton) {
            cartButton.disabled = !hasSelection;
        }

        // Size choices keep the product photo; colours can replace it.
        const imageUrl = usesSizes
            ? originalSource
            : option?.dataset.image || originalSource;
        const imageAlt = usesSizes
            ? originalAlt
            : option?.dataset.alt || originalAlt;

        image.hidden = !imageUrl;
        image.alt = imageAlt;

        if (imageUrl) {
            image.src = imageUrl;
        } else {
            image.removeAttribute("src");
        }

        if (placeholder) {
            placeholder.hidden = Boolean(imageUrl);
        }

        choiceButtons.forEach((button) => {
            button.setAttribute(
                "aria-pressed",
                String(button.dataset.sku === select.value)
            );
        });
    }

    choiceButtons.forEach((button) => {
        button.addEventListener("click", () => {
            if (card.getAttribute("aria-busy") === "true") {
                return;
            }

            select.value = button.dataset.sku;
            select.dispatchEvent(new Event("change", { bubbles: true }));
        });
    });

    // Keep the native dropdown unless every available option has a custom control.
    const hasCompleteControls =
        availableOptions.length > 0 &&
        availableOptions.every((option) =>
            Array.from(choiceButtons).some(
                (button) => button.dataset.sku === option.value
            )
        );

    if (optionGroup && hasCompleteControls) {
        optionGroup.hidden = false;
        select.hidden = true;

        // Sizes retain their label above the square controls.
        if (!usesSizes) {
            card.querySelector(`label[for="${select.id}"]`).hidden = true;
        }
    }

    select.addEventListener("change", updateSelection);
    updateSelection();
});