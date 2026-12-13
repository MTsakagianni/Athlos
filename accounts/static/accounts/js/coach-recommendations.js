(() => {
    const search = document.querySelector("#coach-product-search");
    if (!search) return;

    const category = document.querySelector("#coach-product-category");
    const applyButton = document.querySelector("#coach-apply-filters");
    const selectedList = document.querySelector("#coach-selected-products");
    const results = document.querySelector("#coach-product-results");
    const resultStatus = document.querySelector("#coach-product-results-status");
    const count = document.querySelector("#coach-product-count");
    const limit = document.querySelector("#coach-product-limit");
    const details = JSON.parse(document.querySelector("#coach-product-details").textContent);
    const maxSelected = 3;
    let appliedCategory = category.value;

    const items = [...results.querySelectorAll("[data-coach-product]")].map((row) => {
        const option = row.querySelector(".coach-product-option");
        const checkbox = option.querySelector("input");
        const button = row.querySelector("[data-product-action]");
        const product = details[checkbox.value];

        const name = document.createElement("span");
        name.className = "coach-product-name";
        name.textContent = product.name;
        row.insertBefore(name, button);

        if (product.image_url) {
            const image = document.createElement("img");
            image.src = product.image_url;
            image.alt = "";
            image.width = 40;
            image.height = 40;
            image.loading = "lazy";
            row.prepend(image);
        }

        // Django submits this checkbox even when its visual control is hidden.
        option.hidden = true;
        button.hidden = false;

        // Show an already selected match in the results without a second checkbox.
        const selectedMatch = row.cloneNode(true);
        selectedMatch.querySelector(".coach-product-option").remove();

        const selectedLabel = selectedMatch.querySelector("[data-product-action]");
        selectedLabel.replaceWith(document.createTextNode("Already selected"));

        button.addEventListener("click", () => {
            checkbox.checked = !checkbox.checked;
            updatePicker();
            search.focus();
        });

        return { row, checkbox, button, product, selectedMatch };
    });

    function updatePicker() {
        const query = search.value.trim().toLowerCase();
        const selectedCount = items.filter(({ checkbox }) => checkbox.checked).length;
        const atLimit = selectedCount >= maxSelected;
        let matchCount = 0;

        for (const { row, checkbox, button, product, selectedMatch } of items) {
            const selected = checkbox.checked;
            const matches = product.name.toLowerCase().includes(query)
                && (!appliedCategory || product.category_id === appliedCategory);

            if (matches) matchCount += 1;

            if (selected) {
                selectedList.append(row);
                row.hidden = false;
                results.append(selectedMatch);
                selectedMatch.hidden = !matches;
            } else {
                selectedMatch.remove();
                results.append(row);
                row.hidden = !matches;
            }

            button.textContent = selected ? "Remove" : "Add";
            button.setAttribute("aria-label", `${button.textContent} ${product.name}`);
            button.classList.toggle("btn-outline-secondary", selected);
            button.classList.toggle("btn-outline-primary", !selected);
            button.disabled = !selected && atLimit;
        }

        count.textContent = `${selectedCount} / ${maxSelected}`;
        limit.hidden = !atLimit;
        resultStatus.textContent = matchCount === 0
            ? "No matching products."
            : `${matchCount} matching ${matchCount === 1 ? "product" : "products"}.`;
        resultStatus.hidden = false;
    }

    function applyFilters() {
        appliedCategory = category.value;
        updatePicker();
    }

    function applyOnEnter(event) {
        if (event.key !== "Enter") return;
        event.preventDefault();
        applyFilters();
    }

    search.addEventListener("input", updatePicker);
    search.addEventListener("keydown", applyOnEnter);
    category.addEventListener("keydown", applyOnEnter);
       applyButton.addEventListener("click", applyFilters);

    document.querySelector("#coach-clear-filters").addEventListener("click", () => {
        search.value = "";
        category.value = "";
        applyFilters();
        search.focus();
    });

    const challenge = document.querySelector("#recommendation-challenge");
    const openButton = challenge.form.querySelector('button[type="submit"]');
    const publishForm = search.form;
    const loadedChallenge = publishForm.elements.namedItem("stop_number");
    const publishButton = publishForm.querySelector('button[type="submit"]');

    challenge.addEventListener("keydown", (event) => {
        if (event.key !== "Enter") return;
        event.preventDefault();
        challenge.form.requestSubmit(openButton);
    });

    function updatePublishButton() {
        publishButton.disabled = challenge.value !== loadedChallenge.value;
    }

    challenge.addEventListener("change", updatePublishButton);
    updatePublishButton();
    updatePicker();
})();