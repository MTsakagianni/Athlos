document.querySelectorAll("[data-admin-filters]").forEach((form) => {
    form.addEventListener("keydown", (event) => {
        if (event.key === "Enter" && !event.isComposing &&
            event.target.matches("input[type='search']:not([list]), select")) {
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

function setupAdminSearchSuggestions() {
    const suggestions = document.querySelector("[data-suggestions-url]");
    if (!suggestions) return;

    const form = suggestions.closest("form");
    const search = form.querySelector('input[name="q"]');
    search.insertAdjacentElement("afterend", suggestions);

    let timer;
    let pendingRequest;

    function updateSuggestions() {
        clearTimeout(timer);
        pendingRequest?.abort();
        suggestions.replaceChildren();
        suggestions.hidden = true;

        if (search.value.trim().length < 2) return;

        timer = setTimeout(async () => {
            const request = new AbortController();
            pendingRequest = request;

            const url = new URL(suggestions.dataset.suggestionsUrl, window.location.href);
            for (const [key, value] of new FormData(form)) {
                if (typeof value === "string" && value) {
                    url.searchParams.set(key, value);
                }
            }

            try {
                const response = await fetch(url, { signal: request.signal });
                if (!response.ok) return;

                const data = await response.json();
                if (request.signal.aborted) return;

                for (const name of data.suggestions) {
                    const item = document.createElement("li");
                    const button = document.createElement("button");
                    button.type = "button";
                    button.textContent = name;

                    button.addEventListener("click", () => {
                        search.value = name;
                        suggestions.hidden = true;
                        search.focus();
                    });

                    item.append(button);
                    suggestions.append(item);
                }

                suggestions.hidden = suggestions.children.length === 0;
            } catch {
                // A failed suggestion request leaves the normal search available.
            }
        }, 200);
    }

    search.addEventListener("input", updateSuggestions);
    for (const filter of form.querySelectorAll("select")) {
        filter.addEventListener("change", updateSuggestions);
    }

    form.addEventListener("keydown", (event) => {
        if (event.key === "Escape") {
            clearTimeout(timer);
            pendingRequest?.abort();
            suggestions.hidden = true;
            search.focus();
        }
    });
}

setupAdminSearchSuggestions();

const photoPreview = document.querySelector("#product-photo-preview");

if (photoPreview) {
    const previewImage = photoPreview.querySelector("[data-preview-image]");

    photoPreview.addEventListener("show.bs.modal", (event) => {
        const thumbnail = event.relatedTarget?.querySelector("img");
        if (!thumbnail) return;

        previewImage.src = thumbnail.currentSrc || thumbnail.src;
        previewImage.alt = thumbnail.alt;
    });
}

