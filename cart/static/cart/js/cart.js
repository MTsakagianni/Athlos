(() => {
    "use strict";

    let cartBusy = false;

    // Keep existing rows and controls so updates preserve images and focus.
    function nodeKey(node) {
        return node.nodeType === Node.ELEMENT_NODE
            ? node.getAttribute("data-cart-key") || node.id
            : "";
    }

    function syncNode(current, incoming) {
        if (
            current.nodeType !== incoming.nodeType ||
            current.nodeName !== incoming.nodeName
        ) {
            const replacement = incoming.cloneNode(true);
            current.replaceWith(replacement);
            return replacement;
        }

        if (current.nodeType !== Node.ELEMENT_NODE) {
            if (current.nodeValue !== incoming.nodeValue) {
                current.nodeValue = incoming.nodeValue;
            }
            return current;
        }

        for (const attribute of Array.from(current.attributes)) {
            if (!incoming.hasAttribute(attribute.name)) {
                current.removeAttribute(attribute.name);
            }
        }

        for (const attribute of incoming.attributes) {
            if (current.getAttribute(attribute.name) !== attribute.value) {
                current.setAttribute(attribute.name, attribute.value);
            }
        }

        if (
            current instanceof HTMLInputElement &&
            current.value !== incoming.value
        ) {
            current.value = incoming.value;
        }

        const keyedChildren = new Map(
            Array.from(current.childNodes)
                .filter((child) => nodeKey(child))
                .map((child) => [nodeKey(child), child])
        );

        let cursor = current.firstChild;

        for (const incomingChild of incoming.childNodes) {
            const key = nodeKey(incomingChild);
            let match = key ? keyedChildren.get(key) : cursor;

            // Never reuse an identified section for unrelated incoming content.
            if (!key && match && nodeKey(match)) {
                match = null;
            }

            if (!match) {
                current.insertBefore(incomingChild.cloneNode(true), cursor);
                continue;
            }

            if (match !== cursor) {
                current.insertBefore(match, cursor);
            }

            // Continue from the actual node, including after a replacement.
            const updated = syncNode(match, incomingChild);
            cursor = updated.nextSibling;
        }

        while (cursor) {
            const next = cursor.nextSibling;
            cursor.remove();
            cursor = next;
        }

        return current;
    }

    // Prevent overlapping changes without toggling disabled styles.
    function guardCartInteraction(event) {
        if (!cartBusy || event.key === "Tab") {
            return;
        }

        if (event.target.closest(".cart-page input, .cart-page button, .cart-page select")) {
            event.preventDefault();
            event.stopImmediatePropagation();
        }
    }

    ["click", "keydown", "beforeinput"].forEach((type) => {
        document.addEventListener(type, guardCartInteraction, true);
    });

    async function submitCartForm(form) {
        if (cartBusy || !form.reportValidity()) {
            return;
        }

        const page = document.querySelector(".cart-page");
        const errorMessage = page.querySelector(".cart-inline-error");
        const formData = new FormData(form);

        cartBusy = true;
        page.setAttribute("aria-busy", "true");
        errorMessage.hidden = true;

        try {
            const response = await fetch(form.action, {
                method: "POST",
                body: formData,
                credentials: "same-origin",
            });

            if (!response.ok) {
                throw new Error("Cart update failed.");
            }

            const updatedDocument = new DOMParser().parseFromString(
                await response.text(),
                "text/html"
            );
            const updatedCart = updatedDocument.querySelector(".cart-page");

            if (!updatedCart) {
                throw new Error("Cart response is missing.");
            }

            // The response supplies authoritative prices, stock and saved states.
            updatedCart.setAttribute("aria-busy", "true");
            syncNode(page, updatedCart);

            const currentBadge = document.querySelector("[data-cart-badge]");
            const updatedBadge = updatedDocument.querySelector("[data-cart-badge]");

            if (currentBadge && updatedBadge) {
                syncNode(currentBadge, updatedBadge);
            }

            // Quantity changes and removals also affect the shared cart drawer.
            const currentMiniCart = document.querySelector("#mini-cart");
            const updatedMiniCart = updatedDocument.querySelector("#mini-cart");

            if (currentMiniCart && updatedMiniCart) {
                currentMiniCart.replaceChildren(...updatedMiniCart.childNodes);
            }
        } catch (error) {
            errorMessage.textContent =
                "We could not confirm the change. Refresh the cart before trying again.";
            errorMessage.hidden = false;
        } finally {
            page.removeAttribute("aria-busy");
            cartBusy = false;
        }
    }

    document.addEventListener("change", (event) => {
        const input = event.target.closest(".cart-page .cart-quantity input");

        if (input && !cartBusy) {
            submitCartForm(input.form);
        }
    });

    document.addEventListener("submit", (event) => {
        const form = event.target;

        if (!form.matches(".cart-page form")) {
            return;
        }

        event.preventDefault();
        submitCartForm(form);
    });
})();
