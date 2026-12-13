(() => {
    const route = document.querySelector("#athlos-route");
    const status = document.querySelector("#athlos-progress");
    if (!route || !status) return;

    const checks = [...route.querySelectorAll("[data-athlos-stop]")];
    const dots = [...route.querySelectorAll(".athlos-stop__dot")];
    if (!checks.length) return;

    // Guest progress stays on this browser; members save progress to their account.
    const storageKey = "athlos-demo-completed";
    const progressUrl = route.dataset.progressUrl;

    if (!progressUrl) {
        try {
            const saved = JSON.parse(localStorage.getItem(storageKey) || "[]");
            if (Array.isArray(saved)) {
                checks.forEach((check) => {
                    check.checked = saved.includes(check.dataset.athlosStop);
                });
            }
        } catch {
            // Progress remains available for this visit.
        }
    }

    async function saveProgress(stop, action) {
        const token = route.querySelector('[name="csrfmiddlewaretoken"]').value;
        const response = await fetch(progressUrl, {
            method: "POST",
            headers: { "X-CSRFToken": token },
            body: new URLSearchParams({ stop, action }),
        });

        if (!response.ok || response.redirected) {
            throw new Error("Could not save your progress.");
        }
    }
    function dotPosition(dot) {
        const bounds = dot.getBoundingClientRect();
        return bounds.top + bounds.height / 2 - route.getBoundingClientRect().top;
    }

    function updateRoute() {
        const nextIndex = checks.findIndex((check) => !check.checked);
        const markerIndex = nextIndex === -1 ? checks.length - 1 : nextIndex;
        const start = dotPosition(dots[0]);

        route.style.setProperty("--route-start", `${start}px`);
        route.style.setProperty("--route-length", `${dotPosition(dots.at(-1)) - start}px`);
        route.style.setProperty("--route-progress", `${dotPosition(dots[markerIndex]) - start}px`);

        checks.forEach((check, index) => {
            const stop = check.closest(".athlos-stop");
            stop.classList.toggle("is-complete", check.checked);
            stop.classList.toggle("is-next", index === nextIndex);
        });

        const completed = checks.filter((check) => check.checked).length;
        status.textContent = `${completed} of ${checks.length} challenges complete`;
        const progressCount = document.querySelector("#athlos-progress-count");
if (progressCount) {
    const count = String(completed).padStart(2, "0");
    progressCount.textContent = `${count} / ${checks.length}`;
}
    }

        route.addEventListener("change", async (event) => {
        const check = event.target;
        if (!check.matches("[data-athlos-stop]")) return;

        if (!progressUrl) {
            try {
                const completed = checks.filter((item) => item.checked);
                localStorage.setItem(
                    storageKey,
                    JSON.stringify(completed.map((item) => item.dataset.athlosStop)),
                );
            } catch {
                // Progress remains visible for this visit.
            }
            updateRoute();
            return;
        }

        check.disabled = true;
        updateRoute();

        try {
            await saveProgress(
                check.dataset.athlosStop,
                check.checked ? "complete" : "incomplete",
            );
        } catch {
            check.checked = !check.checked;
            updateRoute();
            status.textContent = "Could not save your progress. Please try again.";
        } finally {
            check.disabled = false;
        }
    });
        function celebrateSummit(button) {
        if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;

        const bounds = button.getBoundingClientRect();
        const burst = document.createElement("div");
        burst.className = "athlos-summit-burst";
        burst.setAttribute("aria-hidden", "true");
        burst.style.left = `${bounds.right - 12}px`;
        burst.style.top = `${bounds.top + bounds.height / 2}px`;
        document.body.append(burst);

        for (let index = 0; index < 36; index += 1) {
            const piece = document.createElement("span");
            const glitter = index % 3 === 0;
            piece.className = glitter
                ? "athlos-summit-burst__piece athlos-summit-burst__spark"
                : "athlos-summit-burst__piece";
            piece.style.backgroundColor = ["#ff388b", "#ffd166", "#fff"][index % 3];
            burst.append(piece);

            const x = Math.random() * 440 - 300;
            const y = Math.random() * 230 + 30;
            const rotation = Math.random() * 720 - 360;

            piece.animate([
                { transform: "translate(0, 0) scale(0.5)", opacity: 0 },
                { transform: `translate(${x * 0.6}px, ${-90 - Math.random() * 120}px) rotate(${rotation / 2}deg)`, opacity: 1, offset: 0.35 },
                { transform: `translate(${x}px, ${y}px) rotate(${rotation}deg)`, opacity: 0 },
            ], {
                duration: 750 + Math.random() * 500,
                delay: Math.random() * 120,
                fill: "both",
            });
        }

        window.setTimeout(() => burst.remove(), 1400);
    }

    route.addEventListener("click", (event) => {
        const button = event.target.closest("[data-athlos-guide-toggle]");
        if (!button) return;

        const guideId = button.getAttribute("aria-controls");
        if (!guideId) return;

        const guide = route.querySelector(`#${CSS.escape(guideId)}`);
        if (!guide) return;
        const isOpening = guide.hidden;

        guide.hidden = !isOpening;
        button.setAttribute("aria-expanded", String(isOpening));

        if (isOpening && progressUrl) {
            const check = button.closest(".athlos-stop").querySelector("[data-athlos-stop]");
            saveProgress(check.dataset.athlosStop, "opened").catch(() => {
                status.textContent = "Could not remember the last challenge you opened.";
            });
        }

        if (isOpening && button.closest(".athlos-stop--summit")) {
            celebrateSummit(button);
        }
        updateRoute();
    });

    function openLinkedGuide() {
        const targetId = window.location.hash.slice(1);
        if (!/^(athlos-guide|coach-question)-\d+$/.test(targetId)) return;

        const target = route.querySelector(`#${CSS.escape(targetId)}`);
        const guide = target?.closest(".athlos-stop__guide");
        if (!guide) return;

        const button = route.querySelector(`[aria-controls="${guide.id}"]`);
        if (!button) return;

        guide.hidden = false;
        button.setAttribute("aria-expanded", "true");
        updateRoute();
        target.scrollIntoView({ block: "center" });
    }

    window.addEventListener("hashchange", openLinkedGuide);
    new ResizeObserver(updateRoute).observe(route);

    updateRoute();
    openLinkedGuide();
})();
