(() => {
    const expiry = document.querySelector("#demo-card-expiry");
    if (!expiry) return;

    // Card fields are unnamed: the browser validates them without submitting them.
    function validateExpiry() {
        expiry.setCustomValidity("");

        const match = /^(0[1-9]|1[0-2])\/([0-9]{2})$/.exec(expiry.value);
        if (!match) return;

        // A card is valid through the end of its expiry month.
        const today = new Date();
        const expiryMonth = Number(match[1]);
        const expiryYear = 2000 + Number(match[2]);

        if (
            expiryYear < today.getFullYear()
            || (expiryYear === today.getFullYear() && expiryMonth < today.getMonth() + 1)
        ) {
            expiry.setCustomValidity("Enter an expiry date that has not passed.");
        }
    }

    expiry.addEventListener("input", validateExpiry);
    expiry.addEventListener("change", validateExpiry);
    validateExpiry();
})();
