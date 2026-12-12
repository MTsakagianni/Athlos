document.addEventListener("submit", async (event) => {
    const form = event.target;
    if (form.id !== "product-review-form") {
        return;
    }

    event.preventDefault();

    const button = form.querySelector('button[type="submit"]');
    const status = form.querySelector("#product-review-status");
    button.disabled = true;
    status.textContent = "Saving your review…";

    try {
        const response = await fetch(form.action, {
            method: "POST",
            body: new FormData(form),
            credentials: "same-origin",
        });
        const data = await response.json();

        if (!response.ok) {
            const fieldErrors = Object.values(data.errors ?? {})
                .flat()
                .map((error) => error.message);
            status.textContent = data.error || fieldErrors.join(" ") || "Could not save your review.";
            return;
        }

                document.querySelector("#product-reviews").outerHTML = data.html;
        document.querySelector("#review-body").value = "";
        document.querySelector('#product-review-form button[type="submit"]')
            .focus({ preventScroll: true });
        updatedStatus.focus();
    } catch {
        status.textContent = "Could not save your review. Please try again.";
    } finally {
        button.disabled = false;
    }
});