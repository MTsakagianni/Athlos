(() => {
    const orderSortForm = document.querySelector(".orders-sort");
    if (!orderSortForm) return;

    const orderSortSelect = orderSortForm.querySelector('select[name="sort"]');
    const orderSortApply = orderSortForm.querySelector('button[type="submit"]');
    if (!orderSortSelect || !orderSortApply) return;

    orderSortSelect.addEventListener("keydown", (event) => {
        if (event.key === "Enter" && !event.repeat) {
            event.preventDefault();
            orderSortForm.requestSubmit(orderSortApply);
        }
    });
})();