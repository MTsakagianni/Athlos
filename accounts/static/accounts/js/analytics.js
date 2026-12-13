(() => {
    const analyticsForm = document.querySelector("#analytics-filters");
    const salesTable = document.querySelector("#analytics-sales");
    const salesBody = salesTable.querySelector("tbody");
    const statusMessage = document.querySelector("#analytics-status");
    const applyButton = analyticsForm.querySelector('button[type="submit"]');

    const bestSellersSection = document.querySelector("#analytics-best-sellers");
    const bestSellersTable = bestSellersSection.querySelector("table");
    const bestSellersBody = bestSellersTable.querySelector("tbody");
    const bestSellersEmpty = bestSellersSection.querySelector("p");

    const euros = new Intl.NumberFormat("en-IE", {
        style: "currency",
        currency: "EUR",
    });

    function renderDailySales(dailySales) {
        salesBody.replaceChildren();

        for (const sale of dailySales) {
            const row = salesBody.insertRow();
            row.insertCell().textContent = sale.day;
            row.insertCell().textContent = sale.orders;
            row.insertCell().textContent = euros.format(Number(sale.revenue));
        }

        salesTable.hidden = dailySales.length === 0;
    }

    function renderBestSellers(products) {
        bestSellersBody.replaceChildren();

        const maxUnits = Number(products[0]?.units ?? 0);

        for (const [index, product] of products.entries()) {
            const row = bestSellersBody.insertRow();
            const rank = index + 1;
            const rankCell = row.insertCell();
            const medals = ["gold", "silver", "bronze"];

            rankCell.textContent = rank;

            if (rank <= medals.length) {
                const medal = document.createElement("span");
                medal.className = `analytics-medal analytics-medal--${medals[index]}`;
                medal.setAttribute("aria-hidden", "true");
                rankCell.append(medal);
            }

            row.insertCell().textContent = product.product__name;

            const unitsCell = row.insertCell();
            const comparison = document.createElement("span");
            const bar = document.createElement("progress");
            const count = document.createElement("span");

            comparison.className = "analytics-units";
            bar.max = maxUnits || 1;
            bar.value = Number(product.units);
            bar.setAttribute("aria-hidden", "true");
            count.textContent = product.units;

            comparison.append(bar, count);
            unitsCell.append(comparison);
        }

        bestSellersTable.hidden = products.length === 0;
        bestSellersEmpty.hidden = products.length > 0;
        bestSellersSection.hidden = false;
    }

    function renderUnsoldProducts(products) {
        const section = document.querySelector("#analytics-unsold");
        const list = section.querySelector("ul");
        const emptyMessage = section.querySelector("p");

        list.replaceChildren();

            for (const product of products) {
            const item = document.createElement("li");
            const link = document.createElement("a");

            link.href = product.url;
            link.textContent = product.name;
            link.target = "_blank";
            link.rel = "noopener";
            link.setAttribute("aria-label", `${product.name} (opens in a new tab)`);

            item.append(link);
            list.append(item);
        }

        section.querySelector("[data-unsold-count]").textContent = products.length;
        emptyMessage.hidden = products.length > 0;
        section.hidden = false;
    }


    function renderMostViewedCategories(categories) {
        const section = document.querySelector("#analytics-most-viewed");
        const table = section.querySelector("table");
        const body = table.querySelector("tbody");
        const emptyMessage = section.querySelector("[data-category-views-empty]");

        body.replaceChildren();

           const maxViews = Number(categories[0]?.views ?? 0);

        for (const category of categories) {
            const row = body.insertRow();
            row.insertCell().textContent = category.category__name;

            const viewsCell = row.insertCell();
            viewsCell.className = "text-end";

            const comparison = document.createElement("span");
            comparison.className = "analytics-units";

            const bar = document.createElement("progress");
            bar.max = maxViews || 1;
            bar.value = Number(category.views);
            bar.setAttribute("aria-hidden", "true");

            const count = document.createElement("span");
            count.textContent = category.views;

            comparison.append(bar, count);
            viewsCell.append(comparison);
        }

        table.hidden = categories.length === 0;
        emptyMessage.hidden = categories.length > 0;
        section.hidden = false;
    }

    let salesChart;
    let chartSnapshot;
    let activeMetric = "revenue";

    const metricButtons = document.querySelectorAll("[data-metric]");
    const chartTitle = document.querySelector("#analytics-chart-title");

    const metrics = {
        orders: {
            label: "Orders",
            title: "Orders over time",
            type: "bar",
            color: "#3046e8",
        },
        revenue: {
            label: "Revenue (€)",
            title: "Revenue over time",
            type: "line",
            color: "#c81e65",
        },
        registrations: {
            label: "New registrations",
            title: "New registrations by week",
            type: "bar",
            color: "#3046e8",
        },
    };

    function buildChartSeries(data, start, end) {
        const sales = new Map(data.daily_sales.map(row => [row.day, row]));
        const registrations = new Map(
            data.daily_registrations.map(row => [row.day, row.registrations])
        );

        const date = new Date(`${start}T00:00:00Z`);
        const lastDate = new Date(`${end}T00:00:00Z`);
        const days = [];
        const orders = [];
        const revenue = [];
        const weeks = new Map();

        while (date <= lastDate) {
            const day = date.toISOString().slice(0, 10);
            const sale = sales.get(day);

            days.push(day);
            orders.push(sale?.orders ?? 0);
            revenue.push(Number(sale?.revenue ?? 0));

            const monday = new Date(date);
            monday.setUTCDate(date.getUTCDate() - (date.getUTCDay() + 6) % 7);
            const week = monday.toISOString().slice(0, 10);
            weeks.set(week, (weeks.get(week) ?? 0) + (registrations.get(day) ?? 0));

            date.setUTCDate(date.getUTCDate() + 1);
        }

        return {
            orders: { labels: days, values: orders },
            revenue: { labels: days, values: revenue },
            registrations: {
                labels: [...weeks.keys()],
                values: [...weeks.values()],
            },
        };
    }

    function renderMetricChart() {
        const section = document.querySelector("#analytics-chart-section");
        const canvas = section.querySelector("canvas");
        const metric = metrics[activeMetric];

        chartTitle.textContent = metric.title;
        canvas.setAttribute("aria-label", metric.title);

        if (!window.Chart || !chartSnapshot) {
            section.hidden = true;
            return;
        }

        const series = chartSnapshot[activeMetric];
        const isRevenue = activeMetric === "revenue";
        const palette = getComputedStyle(canvas);
        const chartColor = palette.getPropertyValue(
            isRevenue ? "--analytics-chart-revenue" : "--analytics-chart-orders"
        ).trim() || metric.color;
        const tickColor = palette.getPropertyValue("--analytics-chart-tick").trim() || "#666";
        const gridColor = palette.getPropertyValue("--analytics-chart-grid").trim() || "rgba(0, 0, 0, 0.1)";

        salesChart?.destroy();
        section.hidden = false;

        salesChart = new window.Chart(canvas, {
            type: metric.type,
            data: {
                labels: series.labels,
                datasets: [{
                    label: metric.label,
                    data: series.values,
                    borderColor: chartColor,
                    backgroundColor: isRevenue ? chartColor + "20" : chartColor,
                    fill: isRevenue,
                    borderWidth: 2,
                    borderRadius: 3,
                    maxBarThickness: 26,
                    pointRadius: 2,
                }],
            },
            options: {
                maintainAspectRatio: false,
                plugins: { legend: { display: false } },
                scales: {
                    x: {
                        grid: { display: false },
                        ticks: {
                            color: tickColor,
                            maxTicksLimit: 7,
                            maxRotation: 0,
                            callback(value) {
                                const date = this.getLabelForValue(value);
                                return new Intl.DateTimeFormat("en-GB", {
                                    day: "numeric",
                                    month: "short",
                                    timeZone: "UTC",
                                }).format(new Date(`${date}T00:00:00Z`));
                            },
                        },
                    },
                    y: {
                        beginAtZero: true,
                        grid: { color: gridColor },
                        ticks: isRevenue
                            ? { color: tickColor, callback: value => euros.format(value) }
                            : { color: tickColor, precision: 0 },
                    },
                },
            },
        });
    }

    for (const button of metricButtons) {
        button.addEventListener("click", () => {
            activeMetric = button.dataset.metric;

            for (const card of metricButtons) {
                card.setAttribute("aria-pressed", String(card === button));
            }

            renderMetricChart();
        });
    }

    async function loadSales() {
        const url = new URL(analyticsForm.action);
        url.search = new URLSearchParams(new FormData(analyticsForm)).toString();

        applyButton.disabled = true;
        salesTable.hidden = true;
        bestSellersSection.hidden = true;
        document.querySelector("#analytics-unsold").hidden = true;
        document.querySelector("#analytics-most-viewed").hidden = true;
        document.querySelector("#analytics-chart-section").hidden = true;
        const totalsPanel = document.querySelector("#analytics-totals");
        totalsPanel.hidden = true;
        chartSnapshot = null;

        try {
            const response = await fetch(url);
            const data = await response.json();

            if (response.status === 400 && data.errors) {
                statusMessage.textContent = Object.values(data.errors)
                    .flat()
                    .map(error => error.message)
                    .join(" ");
                return;
            }

            if (!response.ok) {
                throw new Error("Could not load sales");
            }

            renderDailySales(data.daily_sales);
            totalsPanel.querySelector("[data-order-count]").textContent = data.totals.orders;
            totalsPanel.querySelector("[data-revenue-total]").textContent =
                euros.format(Number(data.totals.revenue));
            totalsPanel.hidden = false;
            renderBestSellers(data.best_sellers);
            renderUnsoldProducts(data.unsold_products);
                    renderMostViewedCategories(data.most_viewed_categories);
            totalsPanel.querySelector("[data-registration-count]").textContent =
                data.daily_registrations.reduce((total, row) => total + row.registrations, 0);

            chartSnapshot = buildChartSeries(
                data,
                url.searchParams.get("start"),
                url.searchParams.get("end"),
            );
            renderMetricChart();

            statusMessage.textContent = data.daily_sales.length
                ? "Sales updated."
                : "No sales in this period.";
        } catch {
            statusMessage.textContent = "Could not load sales. Please try again.";
        } finally {
            applyButton.disabled = false;
        }
    }

    const categorySelect = analyticsForm.querySelector('select[name="category"]');

    categorySelect.addEventListener("keydown", event => {
        if (event.key === "Enter") {
            event.preventDefault();

            if (!applyButton.disabled) {
                analyticsForm.requestSubmit();
            }
        }
    });

    analyticsForm.addEventListener("submit", event => {
        event.preventDefault();
        loadSales();
    });

    // Redraw from the existing data when the theme changes.
    document.addEventListener("athlos:themechange", () => {
        if (chartSnapshot) renderMetricChart();
    });

    loadSales();
})();
