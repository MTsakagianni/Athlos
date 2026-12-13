(() => {
    document.querySelectorAll("[data-admin-filters]").forEach((form) => {
            let filterReadyToApply = null;
        function openFilterChoices(select) {
            const field = select.closest(".admin-field");
            if (!field) return;

            const menu = document.createElement("ul");
            menu.className = "admin-search-suggestions admin-filter-keyboard-menu";
            menu.setAttribute(
                "aria-label",
                select.labels[0]?.textContent.trim() || "Filter options"
            );

            const buttons = [];
            let selectedButton;

            for (const option of select.options) {
                if (option.disabled || option.parentElement.disabled) continue;

                const item = document.createElement("li");
                const button = document.createElement("button");
                button.type = "button";
                button.textContent = option.textContent;

                if (option.selected) {
                    selectedButton = button;
                }

                            function selectOption() {
                    select.value = option.value;
                    filterReadyToApply = select;
                    select.focus();
                    menu.remove();
                }

                button.addEventListener("click", selectOption);

                button.addEventListener("keydown", (event) => {
                    if (event.key === "Enter" && !event.isComposing) {
                        event.preventDefault();
                    }
                });

                button.addEventListener("keyup", (event) => {
                    if (event.key === "Enter" && !event.isComposing) {
                        event.preventDefault();
                        selectOption();
                    }
                });

                item.append(button);
                menu.append(item);
                buttons.push(button);
            }

            if (!buttons.length) return;

            menu.addEventListener("keydown", (event) => {

                if (event.key === "Escape") {
                    event.preventDefault();
                    event.stopPropagation();
                    select.focus();
                    menu.remove();
                    return;
                }

                if (event.key !== "ArrowDown" && event.key !== "ArrowUp") return;

                event.preventDefault();
                const index = buttons.indexOf(document.activeElement);
                const step = event.key === "ArrowDown" ? 1 : -1;
                const next = Math.max(0, Math.min(index + step, buttons.length - 1));
                buttons[next].focus();
            });

            menu.addEventListener("focusout", (event) => {
                if (!menu.contains(event.relatedTarget)) {
                    menu.remove();
                }
            });

            field.classList.add("position-relative");
            select.insertAdjacentElement("afterend", menu);
            (selectedButton || buttons[0]).focus();
        }

                form.addEventListener("keydown", (event) => {
            if (event.key !== "Enter" || event.isComposing) return;

            if (event.target.matches("select:not([multiple])")) {
                event.preventDefault();
                event.stopImmediatePropagation();
                return;
            }

            if (event.target.matches("input[type='search']:not([list])")) {
                event.preventDefault();
                form.requestSubmit();
            }
        }, true);

        form.addEventListener("keyup", (event) => {
            if (event.key !== "Enter" || event.isComposing ||
                !event.target.matches("select:not([multiple])")) {
                return;
            }

            event.preventDefault();
            event.stopImmediatePropagation();
            const select = event.target;

                    if (filterReadyToApply === select) {
                filterReadyToApply = null;
                form.requestSubmit();
                return;
            }

            window.setTimeout(() => {
                if (document.activeElement === select) {
                    openFilterChoices(select);
                }
            }, 0);
        }, true);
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

            form.addEventListener("keydown", (event) => {
            if (event.key !== "ArrowDown" && event.key !== "ArrowUp") {
                return;
            }

            if (suggestions.hidden) {
                return;
            }

            const buttons = Array.from(suggestions.querySelectorAll("button"));
            const currentIndex = buttons.indexOf(event.target);

            if (!buttons.length || (event.target !== search && currentIndex === -1)) {
                return;
            }

            event.preventDefault();

            if (event.target === search) {
                const index = event.key === "ArrowDown" ? 0 : buttons.length - 1;
                buttons[index].focus();
                return;
            }

            const nextIndex = currentIndex + (event.key === "ArrowDown" ? 1 : -1);
            if (nextIndex < 0 || nextIndex >= buttons.length) {
                search.focus();
                return;
            }

            buttons[nextIndex].focus();
        });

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

})();
