const search = document.querySelector("#coach-product-search");

if (search) {
    const rows = [...document.querySelectorAll("[data-coach-product]")];
    const count = document.querySelector("#coach-product-count");

    function updateProductPicker() {
        const query = search.value.trim().toLowerCase();
        const selected = rows.filter((row) => row.querySelector("input").checked).length;

        rows.forEach((row) => {
            const checkbox = row.querySelector("input");
            const matches = row.textContent.toLowerCase().includes(query);

            row.hidden = !checkbox.checked && !matches;
            checkbox.disabled = !checkbox.checked && selected >= 3;
        });

        count.textContent = `${selected} of 3 products selected.`;
    }

    search.addEventListener("input", updateProductPicker);
    search.closest("fieldset").addEventListener("change", updateProductPicker);
    updateProductPicker();
}