(() => {
    const header = document.querySelector(".site-header");
    const control = header?.querySelector("[data-theme-control]");
    const toggle = control?.querySelector("[data-theme-toggle]");
    if (!toggle) return;

    const storageKey = "athlos-theme";
    let theme = "light";

    try {
        if (window.localStorage.getItem(storageKey) === "dark") theme = "dark";
    } catch {
        // The switch still works for the current page when storage is blocked.
    }

    const page = document.documentElement;
    const themedElements = [header];

    if (page.hasAttribute("data-theme-page")) {
        themedElements.push(page);
    } else if (page.hasAttribute("data-theme-route")) {
        // The challenge route has its own palette; only the drawer follows the header.
        const drawer = document.querySelector("#mini-cart");
        if (drawer) themedElements.push(drawer);
    }

    function applyTheme() {
        const dark = theme === "dark";
        themedElements.forEach((element) => {
            if (dark) {
                element.dataset.bsTheme = "dark";
            } else {
                delete element.dataset.bsTheme;
            }
        });
        toggle.setAttribute("aria-pressed", String(dark));
        document.dispatchEvent(new Event("athlos:themechange"));
    }

    toggle.addEventListener("click", () => {
        theme = theme === "dark" ? "light" : "dark";
        applyTheme();

        try {
            window.localStorage.setItem(storageKey, theme);
        } catch {
            // The applied theme stays active until the user leaves this page.
        }
    });

    applyTheme();
    control.hidden = false;
})();
