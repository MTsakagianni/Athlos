document.querySelectorAll("[data-admin-filters]").forEach((form) => {
    form.addEventListener("keydown", (event) => {
        if (event.key === "Enter" && !event.isComposing &&
            event.target.matches("input[type='search'], select")) {
            event.preventDefault();
            form.requestSubmit();
        }
    });
});

document.querySelectorAll("[data-confirm-delete]").forEach((form) => {
    const question = form.closest(".admin-editor").querySelector("[data-delete-question]");
    if (question) {
        form.addEventListener("submit", (event) => {
            if (!window.confirm(question.textContent.trim())) {
                event.preventDefault();
            }
        });
    }
});

document.querySelectorAll("[data-generate-sku]").forEach((name) => {
    const sku = name.form.querySelector("[name='sku']");
    const previewSku = () => {
        const value = name.value.normalize("NFKD").replace(/[^\x00-\x7F]/g, "")
            .replace(/[^a-z0-9_\s-]/gi, "").trim().replace(/[-\s]+/g, "-")
            .replace(/^[-_]+|[-_]+$/g, "").replace(/_/g, "-").toLowerCase();
        sku.value = name.value.trim() ? (value || "product").slice(0, 50) : "";
    };

    name.addEventListener("input", previewSku);
    previewSku();
});
