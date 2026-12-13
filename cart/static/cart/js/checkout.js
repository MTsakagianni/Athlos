(() => {
    const deliveryFees = JSON.parse(
        document.querySelector("#checkout-delivery-fees").textContent
    );
    const subtotal = Number(document.querySelector("#checkout-subtotal").dataset.amount);
    const deliveryOptions = document.querySelectorAll('input[name="delivery_method"]');
    const feeOutput = document.querySelector("#checkout-delivery-fee");
    const totalOutput = document.querySelector("#checkout-total");
    const lockerFields = document.querySelector("#checkout-locker-fields");

    function updateDelivery() {
        const selected = document.querySelector('input[name="delivery_method"]:checked');
        const fee = Number(deliveryFees[selected?.value] ?? 0);

        feeOutput.textContent = fee ? `€${fee.toFixed(2)}` : "Free";
        totalOutput.textContent = `€${(subtotal + fee).toFixed(2)}`;
        lockerFields.hidden = selected?.value !== "locker";
    }

    deliveryOptions.forEach((option) => option.addEventListener("change", updateDelivery));
    updateDelivery();

    const checkoutSubmit = document.querySelector("#checkout-submit");
    const paymentOptions = document.querySelectorAll('input[name="payment_method"]');

    function updateCheckoutSubmit() {
        const selected = document.querySelector('input[name="payment_method"]:checked');
        checkoutSubmit.textContent = selected?.value === "card"
            ? "Continue to payment"
            : selected
                ? "Place demo order"
                : "Continue";
    }

    paymentOptions.forEach((option) => {
        option.addEventListener("change", updateCheckoutSubmit);
    });
    updateCheckoutSubmit();
})();
