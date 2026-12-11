const analyticsForm = document.querySelector("#analytics-filters");
const salesTable = document.querySelector("#analytics-sales");
const salesBody = salesTable.querySelector("tbody");
const statusMessage = document.querySelector("#analytics-status");
const applyButton = analyticsForm.querySelector('button[type="submit"]');

const bestSellersSection = document.querySelector("#analytics-best-sellers");
const bestSellersList = bestSellersSection.querySelector("ol");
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
    bestSellersList.replaceChildren();

    for (const product of products) {
        const item = document.createElement("li");
        const unitLabel = product.units === 1 ? "unit" : "units";
        item.textContent = `${product.product__name} · ${product.units} ${unitLabel}`;
        bestSellersList.append(item);
    }

    bestSellersEmpty.hidden = products.length > 0;
    bestSellersSection.hidden = false;
}

function renderUnsoldProducts(products) {
    const section = document.querySelector("#analytics-unsold");
    const list = section.querySelector("ul");
    const emptyMessage = section.querySelector("p");

    list.replaceChildren();

    for (const name of products) {
        const item = document.createElement("li");
        item.textContent = name;
        list.append(item);
    }

    section.querySelector("[data-unsold-count]").textContent = products.length;
    emptyMessage.hidden = products.length > 0;
    section.hidden = false;
}


function renderRegistrations(registrations) {
    const section = document.querySelector("#analytics-registrations");
    const table = section.querySelector("table");
    const body = table.querySelector("tbody");
    const emptyMessage = section.querySelector("[data-registrations-empty]");

    body.replaceChildren();

    for (const day of registrations) {
        const row = body.insertRow();
        row.insertCell().textContent = day.day;
        row.insertCell().textContent = day.registrations;
    }

    table.hidden = registrations.length === 0;
    emptyMessage.hidden = registrations.length > 0;
    section.hidden = false;
}

let salesChart;

function renderSalesChart(dailySales, start, end) {
    const section = document.querySelector("#analytics-chart-section");
    const canvas = section.querySelector("canvas");

    if (!window.Chart) {
        section.hidden = true;
        return;
    }

    const salesByDay = new Map(dailySales.map(sale => [sale.day, sale]));
    const labels = [];
    const orders = [];
    const revenue = [];
    const date = new Date(`${start}T00:00:00Z`);
    const lastDate = new Date(`${end}T00:00:00Z`);

    while (date <= lastDate) {
        const day = date.toISOString().slice(0, 10);
        const sale = salesByDay.get(day);

        labels.push(day);
        orders.push(sale?.orders ?? 0);
        revenue.push(Number(sale?.revenue ?? 0));
        date.setUTCDate(date.getUTCDate() + 1);
    }

    salesChart?.destroy();
    section.hidden = false;

    salesChart = new window.Chart(canvas, {
        type: "line",
        data: {
            labels,
            datasets: [
                {
                    label: "Orders",
                    data: orders,
                    borderColor: "#3046d5",
                },
                {
                    label: "Revenue (€)",
                    data: revenue,
                    borderColor: "#bb2460",
                    yAxisID: "revenue",
                },
            ],
        },
        options: {
            scales: {
                y: {
                    beginAtZero: true,
                    ticks: { precision: 0 },
                },
                revenue: {
                    beginAtZero: true,
                    position: "right",
                    grid: { drawOnChartArea: false },
                },
            },
        },
    });
}

async function loadSales() {
    const url = new URL(analyticsForm.action);
    url.search = new URLSearchParams(new FormData(analyticsForm)).toString();

    applyButton.disabled = true;
    salesTable.hidden = true;
    bestSellersSection.hidden = true;
    document.querySelector("#analytics-unsold").hidden = true;
    document.querySelector("#analytics-registrations").hidden = true;
    document.querySelector("#analytics-chart-section").hidden = true;
    const totalsPanel = document.querySelector("#analytics-totals");
    totalsPanel.hidden = true;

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
        renderRegistrations(data.daily_registrations);
        renderSalesChart(
            data.daily_sales,
            url.searchParams.get("start"),
            url.searchParams.get("end"),
        );

        statusMessage.textContent = data.daily_sales.length
            ? "Sales updated."
            : "No sales in this period.";
    } catch {
        statusMessage.textContent = "Could not load sales. Please try again.";
    } finally {
        applyButton.disabled = false;
    }
}

analyticsForm.addEventListener("submit", event => {
    event.preventDefault();
    loadSales();
});

loadSales();