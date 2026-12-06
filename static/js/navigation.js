"use strict";

(() => {
    const disclosures = Array.from(document.querySelectorAll(".shop-categories__dropdown"));
    const shopToggle = document.querySelector('.site-header [data-bs-toggle="dropdown"]');

    function closeDisclosure(menu, restoreFocus = false) {
        menu.open = false;
        if (restoreFocus) menu.querySelector("summary").focus();
    }

    disclosures.forEach((menu) => {
        const toggle = menu.querySelector("summary");
        const links = Array.from(menu.querySelectorAll("a"));

        toggle.addEventListener("keydown", (event) => {
            if (["Enter", " "].includes(event.key)) {
                // Prevent a second native activation after explicitly toggling.
                event.preventDefault();
                menu.open = !menu.open;
            } else if (["ArrowDown", "ArrowUp"].includes(event.key)) {
                event.preventDefault();
                event.stopPropagation();
                menu.open = true;
                (event.key === "ArrowDown" ? links[0] : links.at(-1))?.focus();
            }
        });

        menu.addEventListener("toggle", () => {
            if (menu.open) {
                disclosures.forEach((other) => {
                    if (other !== menu) closeDisclosure(other);
                });
                if (shopToggle && window.bootstrap) {
                    window.bootstrap.Dropdown.getInstance(shopToggle)?.hide();
                }
            }
        });

        menu.addEventListener("keydown", (event) => {
            const index = links.indexOf(document.activeElement);
            if (index < 0) return;
            let target = index;
            if (event.key === "ArrowDown") target = (index + 1) % links.length;
            else if (event.key === "ArrowUp") target = (index + links.length - 1) % links.length;
            else if (event.key === "Home") target = 0;
            else if (event.key === "End") target = links.length - 1;
            else return;
            event.preventDefault();
            links[target].focus();
        });
    });

    document.addEventListener("click", (event) => {
        disclosures.forEach((menu) => {
            if (!menu.contains(event.target) || event.target.closest("a")) closeDisclosure(menu);
        });
    });

    document.addEventListener("keydown", (event) => {
        if (event.key !== "Escape") return;
        disclosures.forEach((menu) => {
            if (menu.open) closeDisclosure(menu, menu.contains(document.activeElement));
        });
    });

    // Bootstrap owns the main Shop menu; retain its outside-click and Esc handling.
    if (shopToggle) {
        shopToggle.addEventListener("show.bs.dropdown", () => {
            disclosures.forEach((menu) => closeDisclosure(menu));
        });
        shopToggle.addEventListener("keydown", (event) => {
            if (["Enter", " "].includes(event.key)) {
                event.preventDefault();
                shopToggle.click();
            }
        });
    }
})();

(() => {
    const home = document.querySelector('.site-navigation a[aria-current="page"]');
    const myAthlos = document.querySelector("#nav-my-athlos");

    if (!home || !myAthlos || home.pathname !== myAthlos.pathname) return;

    function updateHomeNavigation() {
        const onMyAthlos = window.location.hash === myAthlos.hash;

        if (onMyAthlos) {
            home.removeAttribute("aria-current");
            myAthlos.setAttribute("aria-current", "location");
        } else {
            home.setAttribute("aria-current", "page");
            myAthlos.removeAttribute("aria-current");
        }
    }

    updateHomeNavigation();
    window.addEventListener("hashchange", updateHomeNavigation);
})();
