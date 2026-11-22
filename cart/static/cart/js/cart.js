"use strict";

let cartBusy = false;

async function submitCartForm(form) {
    if (cartBusy) {
        return;
    }

    const page = document.querySelector(".cart-page");
    const errorMessage = page.querySelector(".cart-inline-error");

    // Collect values before disabling the controls.
    const formData = new FormData(form);
    const controls = page.querySelectorAll("input, button, select");

    cartBusy = true;
    page.setAttribute("aria-busy", "true");
    errorMessage.hidden = true;

    controls.forEach((control) => {
        control.disabled = true;
    });

    try {
        const response = await fetch(form.action, {
            method: "POST",
            body: formData,
            credentials: "same-origin",
        });

        if (!response.ok) {
            throw new Error("Cart update failed.");
        }

        const html = await response.text();
        const updatedDocument = new DOMParser().parseFromString(
            html,
            "text/html"
        );

        const updatedCart = updatedDocument.querySelector(".cart-page");

        if (!updatedCart) {
            throw new Error("Cart response is missing.");
        }

        page.replaceWith(updatedCart);

        // Refresh the header counter with the server's latest value.
        const currentBadge = document.querySelector("[data-cart-badge]");
        const updatedBadge = updatedDocument.querySelector("[data-cart-badge]");

        if (currentBadge && updatedBadge) {
            currentBadge.replaceWith(updatedBadge);
        }
    } catch (error) {
        errorMessage.textContent =
            "We could not confirm the change. Refresh the cart before trying again.";
        errorMessage.hidden = false;
    } finally {
        controls.forEach((control) => {
            control.disabled = false;
        });

        page.removeAttribute("aria-busy");
        cartBusy = false;
    }
}

// Submit automatically when a valid quantity changes.
document.addEventListener("change", (event) => {
    const input = event.target.closest(".cart-quantity input");

    if (!input) {
        return;
    }

    if (input.reportValidity()) {
        submitCartForm(input.form);
    }
});

// Handle quantity forms, removal, Undo and favourites inside the cart.
document.addEventListener("submit", (event) => {
    const form = event.target;

    if (!form.matches(".cart-page form")) {
        return;
    }

    event.preventDefault();

    if (!cartBusy && form.reportValidity()) {
        submitCartForm(form);
    }
});