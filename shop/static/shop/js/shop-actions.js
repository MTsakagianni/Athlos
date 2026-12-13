(() => {
    "use strict";

    let shopActionBusy = false;

    const addedFeedbackTimers = new WeakMap();

    // Show temporary confirmation without replacing the icon or moving the button.
    function showAddedFeedback(button) {
        if (!button) {
            return;
        }

        clearTimeout(addedFeedbackTimers.get(button));
        button.setAttribute("data-cart-feedback", "✓ Added");

        addedFeedbackTimers.set(
            button,
            setTimeout(() => {
                button.removeAttribute("data-cart-feedback");
                addedFeedbackTimers.delete(button);
            }, 1800)
        );
    }

    // Block conflicting interactions during a save without changing control styles.
    function guardShopInteraction(event) {
        if (!shopActionBusy || event.key === "Tab") {
            return;
        }

        const control = event.target.closest(
            ".product-card button, .product-card select, " +
            ".product-card input, .product-card a, " +
            ".product-detail button, .product-detail input, .product-detail select, " +
            ".product-detail [data-variant]"
        );

        if (control) {
            event.preventDefault();
            event.stopImmediatePropagation();
        }
    }

    ["click", "keydown", "beforeinput"].forEach((type) => {
        document.addEventListener(type, guardShopInteraction, true);
    });

    document.addEventListener("submit", async (event) => {
        const form = event.target;

        if (!form.matches(
            ".favourite-form, .product-card__purchase, .product-purchase"
        )) {
            return;
        }

        // The cart page already has its own asynchronous handling.
        if (form.closest(".cart-page")) {
            return;
        }

        event.preventDefault();

        if (shopActionBusy || !form.reportValidity()) {
            return;
        }

        const formData = new FormData(form);
        const selectedSku = formData.get("variant_sku") || "";
        const favouriteAction = form.matches(".favourite-form");
        const submitButton = event.submitter || Array.from(form.elements).find(
            (control) => control.matches('button[type="submit"]')
        );

        const container = form.closest(
            ".product-card, .product-detail__content"
        );

        let errorElement = container.querySelector(".shop-action-error");

        if (!errorElement) {
            errorElement = document.createElement("p");
            errorElement.className = "shop-action-error";
            errorElement.setAttribute("role", "alert");
            container.append(errorElement);
        }

        errorElement.hidden = true;

        shopActionBusy = true;
        container.setAttribute("aria-busy", "true");

        try {
            const response = await fetch(form.action, {
                method: "POST",
                body: formData,
                credentials: "same-origin",
                headers: {
                    "X-Requested-With": "XMLHttpRequest",
                    "Accept": "application/json",
                },
            });

            const result = await response.json();

            if (!response.ok || !result.ok) {
                throw new Error(result.error || "The change could not be saved.");
            }

            if (favouriteAction) {
                const saved = String(result.is_favourite);

                form.querySelector("button").setAttribute(
                    "aria-pressed",
                    saved
                );

                // Remove an unsaved card from the favourites page.
                const favouritesPage = container.closest(".favourites-page");

                if (favouritesPage && !result.is_favourite) {
                    container.remove();

                    const emptyMessage = favouritesPage.querySelector(
                        "[data-favourites-empty]"
                    );

                    emptyMessage.hidden = Boolean(
                        favouritesPage.querySelector(".product-card")
                    );
                }

                // Product-level favourites apply to every size of the same item.
                const scope = container.closest(".product-detail") || container;

                scope.querySelectorAll(
                    "[data-card-variant] option, [data-variant]"
                ).forEach((choice) => {
                    const sku = choice.matches("option")
                        ? choice.value
                        : choice.dataset.sku;

                    if (result.product_level || sku === selectedSku) {
                        choice.dataset.favourite = saved;
                    }
                });
            } else {
                showAddedFeedback(submitButton);

                // Keep Bootstrap's offcanvas element and refresh its contents.
                const miniCart = document.querySelector("#mini-cart");
                if (miniCart && result.mini_cart_html) {
                    const updatedDocument = new DOMParser().parseFromString(
                        result.mini_cart_html, "text/html"
                    );
                    const updatedMiniCart = updatedDocument.querySelector("#mini-cart");

                    if (updatedMiniCart) {
                        miniCart.replaceChildren(...updatedMiniCart.childNodes);
                    }
                }

                const badge = document.querySelector("[data-cart-badge]");
                if (badge) {
                    badge.replaceChildren();

                    if (result.cart_quantity > 0) {
                        const number = document.createElement("span");
                        number.className = "cart-badge__number";
                        number.setAttribute("aria-hidden", "true");
                        number.textContent = result.cart_quantity;
                        badge.append(number);
                    }

                    const description = document.createElement("span");
                    description.className = "visually-hidden";
                    description.textContent =
                        `${result.cart_quantity} items in cart`;
                    badge.append(description);
                }

                const status = document.querySelector("#shop-action-status");

                if (status) {
                    status.textContent =
                        `Cart now contains ${result.cart_quantity} items.`;
                }
            }
        } catch (error) {
            errorElement.textContent =
                `${error.message} Refresh the page before trying again.`;
            errorElement.hidden = false;
        } finally {
            container.removeAttribute("aria-busy");
            shopActionBusy = false;
        }
    });
})();
