(() => {
    "use strict";

    const priceFilter = document.querySelector("[data-price-filter]");

    if (priceFilter) {
        const minimumInput = priceFilter.querySelector("#id_min_price");
        const maximumInput = priceFilter.querySelector("#id_max_price");

        const slider = priceFilter.querySelector("[data-price-slider]");
        const minimumSlider = priceFilter.querySelector("#price-range-min");
        const maximumSlider = priceFilter.querySelector("#price-range-max");
        const fill = priceFilter.querySelector("[data-price-fill]");

        let ceiling = Number(priceFilter.dataset.ceiling);

        function readPrice(input, fallback) {
            if (input.value === "") {
                return fallback;
            }

            const value = Number(input.value);

            return Number.isInteger(value) &&
                value >= 0 &&
                value <= 100000000
                ? value
                : null;
        }

        function drawRange(minimum, maximum) {
            minimumSlider.max = ceiling;
            maximumSlider.max = ceiling;

            minimumSlider.value = minimum;
            maximumSlider.value = maximum;

            fill.style.left = `${(minimum / ceiling) * 100}%`;
            fill.style.right = `${100 - (maximum / ceiling) * 100}%`;

            minimumSlider.setAttribute(
                "aria-valuetext",
                `${minimum} euros`
            );

            maximumSlider.setAttribute(
                "aria-valuetext",
                `${maximum} euros`
            );
        }

        function syncFromFields() {
            const minimum = readPrice(minimumInput, 0);
            const maximum = readPrice(maximumInput, ceiling);

            maximumInput.setCustomValidity("");

            if (minimum === null || maximum === null) {
                return;
            }

            if (minimum > maximum) {
                maximumInput.setCustomValidity(
                    "Maximum price must be at least the minimum price."
                );
                return;
            }

            ceiling = Math.max(ceiling, minimum, maximum);
            drawRange(minimum, maximum);
        }

        function syncFromSlider(changedSlider) {
            let minimum = Number(minimumSlider.value);
            let maximum = Number(maximumSlider.value);

            if (minimum > maximum) {
                if (changedSlider === minimumSlider) {
                    minimum = maximum;
                } else {
                    maximum = minimum;
                }
            }

            minimumInput.value = minimum;
            maximumInput.value = maximum;
            maximumInput.setCustomValidity("");

            drawRange(minimum, maximum);
        }

        minimumInput.addEventListener("input", syncFromFields);
        maximumInput.addEventListener("input", syncFromFields);

        minimumSlider.addEventListener("input", () => {
            syncFromSlider(minimumSlider);
        });

        maximumSlider.addEventListener("input", () => {
            syncFromSlider(maximumSlider);
        });

        // Keep the focused handle above the other when they overlap.
        [minimumSlider, maximumSlider].forEach((handle) => {
            handle.addEventListener("focus", () => {
                minimumSlider.style.zIndex = "2";
                maximumSlider.style.zIndex = "2";
                handle.style.zIndex = "3";
            });
        });

        slider.hidden = false;
        syncFromFields();
    }
})();
