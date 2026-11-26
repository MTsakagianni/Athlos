(() => {
    const helpElements = document.querySelectorAll("[data-input-help]");

    helpElements.forEach((help) => {
        const inputId = help.dataset.inputHelp;
        const input = document.querySelector(
            `[id="${inputId}"]`
        );

        if (!input) {
            return;
        }

        const updateHelp = () => {
            help.hidden = input.value.length === 0;
        };

        updateHelp();

        input.addEventListener("input", updateHelp);
        input.addEventListener("change", updateHelp);
    });
})();