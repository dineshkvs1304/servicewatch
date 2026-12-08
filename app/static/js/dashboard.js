"use strict";

const state = {
    page: "overview",
    chart: null,
    busy: false,
    timelineOffset: 0,
    timelineLimit: 20,
    timelineHasMore: false,
};

const pageTitles = {
    overview: [
        "Infrastructure Overview",
        "Monitor infrastructure health and operational activity.",
    ],
    services: [
        "Infrastructure Services",
        "Inspect registered services and health observations.",
    ],
    incidents: [
        "Incident Management",
        "Review detected failures and incident resolutions.",
    ],
    recovery: [
        "Automated Recovery",
        "Inspect recovery attempts and remediation outcomes.",
    ],
    deployments: [
        "Deployment Management",
        "Track versioned releases and rollback operations.",
    ],
    timeline: [
        "Audit Timeline",
        "Review persisted operational lifecycle events.",
    ],
};

const $ = (id) => document.getElementById(id);

function setText(id, value) {
    $(id).textContent = value ?? "--";
}

function element(tag, className, value) {
    const node = document.createElement(tag);

    if (className) {
        node.className = className;
    }

    if (value !== undefined && value !== null) {
        node.textContent = String(value);
    }

    return node;
}

function formatNumber(value) {
    return value == null
        ? "--"
        : Number(value).toLocaleString();
}

function percent(value) {
    return value == null
        ? "N/A"
        : `${Number(value).toFixed(2)}%`;
}

function formatDate(value) {
    if (!value) {
        return "--";
    }

    const date = new Date(value);

    return Number.isNaN(date.getTime())
        ? "--"
        : date.toLocaleString();
}

function statusBadge(value) {
    const status = String(value ?? "unknown");
    const safeClass = /^[a-z_]+$/.test(status)
        ? status
        : "unknown";

    return element(
        "span",
        `status ${safeClass}`,
        status.replaceAll("_", " "),
    );
}

async function api(path, options = {}) {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 15000);

    try {
        const response = await fetch(path, {
            ...options,
            signal: controller.signal,
            headers: {
                Accept: "application/json",
                ...(options.headers || {}),
            },
            cache: "no-store",
        });

        if (!response.ok) {
            throw new Error(
                `Request failed (${response.status}): ${path}`,
            );
        }

        return await response.json();
    } finally {
        clearTimeout(timeout);
    }
}

function showError(message) {
    const banner = $("error-banner");

    banner.textContent = message;
    banner.hidden = false;
}

function clearError() {
    $("error-banner").hidden = true;
}

function setConnection(status, label) {
    const node = $("connection-status");

    node.className = `connection ${status}`;
    node.textContent = label;
}

function emptyTable(id, columns, message) {
    const body = $(id);
    body.replaceChildren();

    const row = element("tr");
    const cell = element("td", "empty-state", message);

    cell.colSpan = columns;
    row.append(cell);
    body.append(row);
}

function appendRow(body, values) {
    const row = element("tr");

    for (const value of values) {
        const cell = element("td");

        if (value instanceof Node) {
            cell.append(value);
        } else {
            cell.textContent = value ?? "--";
        }

        row.append(cell);
    }

    body.append(row);
}

function renderTable(id, rows, columns, mapper) {
    const body = $(id);
    body.replaceChildren();

    if (!rows.length) {
        emptyTable(id, columns, "No records available");
        return;
    }

    for (const row of rows) {
        appendRow(body, mapper(row));
    }
}

function renderTimeline(id, events) {
    const container = $(id);
    container.replaceChildren();

    if (!events.length) {
        container.append(
            element("div", "empty-state", "No audit events available"),
        );
        return;
    }

    for (const event of events) {
        const item = element("div", "timeline-item");

        const dot = element(
            "div",
            event.outcome === "failure"
                ? "timeline-dot failure"
                : "timeline-dot",
        );

        const body = element("div", "timeline-body");

        body.append(
            element("strong", "", event.action),
            element(
                "p",
                "",
                `${event.resource_type} #${event.resource_id ?? "--"}`
                + ` · ${event.actor} · ${formatDate(event.created_at)}`,
            ),
        );

        item.append(dot, body, statusBadge(event.outcome));
        container.append(item);
    }
}

function renderOverviewServices(services, availability) {
    const container = $("overview-services");
    container.replaceChildren();

    const availabilityMap = new Map(
        availability.services.map(
            (item) => [item.service_id, item],
        ),
    );

    if (!services.length) {
        container.append(
            element("div", "empty-state", "No services registered"),
        );
        return;
    }

    for (const service of services) {
        const row = element("div", "service-row");
        const details = element("div");

        details.append(
            element("div", "service-name", service.name),
            element(
                "div",
                "service-meta",
                `${service.unit_name} · Port ${service.port ?? "N/A"}`,
            ),
        );

        const status = element("div", "service-status");

        status.append(
            statusBadge(service.enabled ? service.status : "disabled"),
            element(
                "span",
                "service-meta",
                `Availability: ${percent(
                    availabilityMap.get(service.id)?.availability_percent,
                )}`,
            ),
        );

        row.append(details, status);
        container.append(row);
    }
}

function renderHostOptions(hosts) {
    const select = $("host-select");
    const previous = select.value;

    select.replaceChildren();

    for (const host of hosts.filter((item) => item.enabled)) {
        const option = element("option", "", host.hostname);

        option.value = String(host.id);
        select.append(option);
    }

    if (!select.options.length) {
        const option = element("option", "", "No enabled hosts");

        option.value = "";
        select.append(option);
    }

    if ([...select.options].some((item) => item.value === previous)) {
        select.value = previous;
    }
}

function renderResourceChart(points) {
    if (typeof Chart === "undefined") {
        throw new Error("Chart.js could not be loaded");
    }

    const labels = points.map(
        (point) => formatDate(point.recorded_at),
    );

    const datasets = [
        {
            label: "CPU",
            data: points.map((point) => point.cpu_percent),
            borderColor: "#38bdf8",
        },
        {
            label: "Memory",
            data: points.map((point) => point.memory_percent),
            borderColor: "#a78bfa",
        },
        {
            label: "Disk",
            data: points.map((point) => point.disk_percent),
            borderColor: "#4ade80",
        },
    ].map((dataset) => ({
        ...dataset,
        borderWidth: 2,
        pointRadius: 0,
        pointHoverRadius: 4,
        tension: 0.2,
        fill: false,
    }));

    if (state.chart) {
        state.chart.data.labels = labels;
        state.chart.data.datasets = datasets;
        state.chart.update("none");
        return;
    }

    state.chart = new Chart($("resource-chart"), {
        type: "line",
        data: { labels, datasets },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            animation: false,
            interaction: {
                mode: "index",
                intersect: false,
            },
            plugins: {
                legend: {
                    labels: {
                        color: "#94a3b8",
                        usePointStyle: true,
                    },
                },
            },
            scales: {
                x: {
                    ticks: {
                        color: "#94a3b8",
                        maxTicksLimit: 7,
                        maxRotation: 0,
                    },
                    grid: {
                        color: "#263449",
                    },
                },
                y: {
                    min: 0,
                    max: 100,
                    ticks: {
                        color: "#94a3b8",
                        callback: (value) => `${value}%`,
                    },
                    grid: {
                        color: "#263449",
                    },
                },
            },
        },
    });
}

async function loadTrends() {
    const hostId = $("host-select").value;
    const hours = $("time-window").value;

    if (!hostId) {
        renderResourceChart([]);

        for (const id of [
            "cpu-current",
            "memory-current",
            "disk-current",
            "load-current",
        ]) {
            setText(id, "--");
        }

        setText("chart-caption", "No enabled hosts available.");
        return;
    }

    const trend = await api(
        `/api/v1/operations/hosts/${hostId}/trends`
        + `?hours=${hours}&limit=1000`,
    );

    renderResourceChart(trend.points);

    const latest = trend.points.at(-1);

    setText("cpu-current", percent(latest?.cpu_percent));
    setText("memory-current", percent(latest?.memory_percent));
    setText("disk-current", percent(latest?.disk_percent));
    setText(
        "load-current",
        latest ? latest.load_average.toFixed(2) : "--",
    );

    const description = trend.points.length
        ? `Showing ${trend.returned_records} of `
          + `${trend.total_records} observations. `
          + `Latest sample: ${formatDate(latest.recorded_at)}`
        : "No observations within the selected time window.";

    setText("chart-caption", description);
}

async function loadOverview() {
    const [
        overview,
        hosts,
        services,
        availability,
        deployments,
        timeline,
        activeRelease,
    ] = await Promise.all([
        api("/api/v1/operations/overview"),
        api("/api/v1/operations/hosts"),
        api("/api/v1/services"),
        api("/api/v1/operations/availability?hours=24"),
        api("/api/v1/deployments?limit=5"),
        api("/api/v1/operations/timeline?limit=5"),
        api("/api/v1/deployments/active"),
    ]);

    const healthy = overview.service_statuses.find(
        (item) => item.status === "healthy",
    )?.count ?? 0;

    setText("metric-services", formatNumber(overview.monitored_services));
    setText("metric-hosts", `Registered hosts: ${overview.total_hosts}`);
    setText("metric-healthy", formatNumber(healthy));
    setText("metric-incidents", formatNumber(overview.active_incidents));
    setText("metric-recovery", formatNumber(overview.recovery_attempts));
    setText("metric-deployments", formatNumber(overview.total_deployments));
    setText("metric-checks", formatNumber(overview.stored_health_checks));

    renderHostOptions(hosts);
    renderOverviewServices(services, availability);

    setText("active-version", activeRelease.version ?? "No release");

    $("active-release-health").replaceChildren(
        statusBadge(activeRelease.healthy ? "healthy" : "degraded"),
    );

    renderTable(
        "overview-deployments",
        deployments,
        2,
        (item) => [
            item.version,
            statusBadge(item.status),
        ],
    );

    renderTimeline("overview-timeline", timeline.items);

    await loadTrends();
}

async function inspectService(service) {
    try {
        const result = await api(
            `/api/v1/network/${service.id}/health`,
        );

        setText("service-details-title", `${service.name} — Live Health`);

        setText(
            "service-details-content",
            JSON.stringify(result, null, 2),
        );

        $("service-details").hidden = false;
    } catch (error) {
        showError(error.message);
    }
}

async function loadServices() {
    const [services, availability] = await Promise.all([
        api("/api/v1/services"),
        api("/api/v1/operations/availability?hours=24"),
    ]);

    const availabilityMap = new Map(
        availability.services.map(
            (item) => [item.service_id, item],
        ),
    );

    renderTable(
        "services-table",
        services,
        7,
        (service) => {
            const button = element("button", "button", "Inspect");

            button.disabled = !service.enabled;

            button.addEventListener(
                "click",
                () => inspectService(service),
            );

            return [
                service.name,
                service.unit_name,
                service.port,
                statusBadge(
                    service.enabled ? service.status : "disabled",
                ),
                percent(
                    availabilityMap.get(service.id)?.availability_percent,
                ),
                service.auto_recover ? "Opted in" : "Disabled",
                button,
            ];
        },
    );
}

async function acknowledgeIncident(incidentId) {
    if (!window.confirm(`Acknowledge incident #${incidentId}?`)) {
        return;
    }

    try {
        await api(
            `/api/v1/incidents/${incidentId}/acknowledge`,
            {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                },
                body: JSON.stringify({
                    actor: "dashboard-operator",
                }),
            },
        );

        await refresh();
    } catch (error) {
        showError(error.message);
    }
}

async function loadIncidents() {
    const params = new URLSearchParams({ limit: "100" });
    const filter = $("incident-filter").value;

    if (filter) {
        params.set("status", filter);
    }

    const incidents = await api(
        `/api/v1/incidents?${params}`,
    );

    renderTable(
        "incidents-table",
        incidents,
        7,
        (incident) => {
            const button = element("button", "button", "Acknowledge");

            button.disabled = incident.status !== "open";

            button.addEventListener(
                "click",
                () => acknowledgeIncident(incident.id),
            );

            return [
                incident.id,
                incident.title,
                statusBadge(incident.severity),
                statusBadge(incident.status),
                incident.failure_count,
                formatDate(incident.detected_at),
                button,
            ];
        },
    );
}

async function loadRecovery() {
    const [statistics, attempts] = await Promise.all([
        api("/api/v1/recovery/statistics"),
        api("/api/v1/recovery/attempts?limit=100"),
    ]);

    setText("recovery-total", statistics.total_attempts);
    setText("recovery-success", statistics.successful_attempts);
    setText("recovery-failed", statistics.failed_attempts);
    setText("recovery-rate", percent(statistics.success_rate_percent));

    renderTable(
        "recovery-table",
        attempts,
        7,
        (attempt) => [
            attempt.id,
            attempt.incident_id,
            attempt.attempt_number,
            attempt.action,
            statusBadge(attempt.status),
            attempt.exit_code,
            formatDate(attempt.started_at),
        ],
    );
}

async function loadDeployments() {
    const [statistics, deployments] = await Promise.all([
        api("/api/v1/deployments/statistics"),
        api("/api/v1/deployments?limit=100"),
    ]);

    setText("deployment-total", statistics.total_deployments);
    setText("deployment-success", statistics.successful_deployments);
    setText("deployment-rollback", statistics.rolled_back_deployments);
    setText("deployment-rate", percent(statistics.success_rate_percent));

    renderTable(
        "deployments-table",
        deployments,
        6,
        (deployment) => [
            deployment.id,
            deployment.version,
            deployment.previous_version,
            statusBadge(deployment.status),
            formatDate(deployment.started_at),
            deployment.output,
        ],
    );
}

async function loadTimeline() {
    const params = new URLSearchParams({
        limit: String(state.timelineLimit),
        offset: String(state.timelineOffset),
    });

    const resource = $("timeline-resource").value;
    const outcome = $("timeline-outcome").value;

    if (resource) {
        params.set("resource_type", resource);
    }

    if (outcome) {
        params.set("outcome", outcome);
    }

    const result = await api(
        `/api/v1/operations/timeline?${params}`,
    );

    state.timelineHasMore = result.has_more;

    renderTimeline("timeline-events", result.items);

    const start = result.items.length ? result.offset + 1 : 0;
    const end = result.items.length
        ? result.offset + result.items.length
        : 0;

    setText(
        "timeline-page-info",
        `${start}–${end} of ${result.total}`,
    );

    $("timeline-previous").disabled = state.timelineOffset === 0;
    $("timeline-next").disabled = !state.timelineHasMore;
}

const loaders = {
    overview: loadOverview,
    services: loadServices,
    incidents: loadIncidents,
    recovery: loadRecovery,
    deployments: loadDeployments,
    timeline: loadTimeline,
};

async function refresh() {
    if (state.busy) {
        return;
    }

    state.busy = true;
    $("refresh-button").disabled = true;

    const currentPage = state.page;

    try {
        await api("/ready");
        await loaders[currentPage]();

        setConnection("connected", "Connected");
        clearError();

        setText(
            "last-updated",
            `Last updated: ${new Date().toLocaleTimeString()}`,
        );
    } catch (error) {
        setConnection("disconnected", "Refresh failed");

        showError(
            `Unable to refresh dashboard: ${error.message}. `
            + "Previously loaded data may be stale.",
        );
    } finally {
        state.busy = false;
        $("refresh-button").disabled = false;

        if (state.page !== currentPage) {
            void refresh();
        }
    }
}

function navigate(page) {
    if (!loaders[page]) {
        return;
    }

    state.page = page;

    document.querySelectorAll(".page").forEach((section) => {
        section.classList.toggle(
            "active",
            section.id === `page-${page}`,
        );
    });

    document.querySelectorAll(".nav-item").forEach((button) => {
        const active = button.dataset.page === page;

        button.classList.toggle("active", active);
        button.setAttribute("aria-current", active ? "page" : "false");
    });

    setText("page-title", pageTitles[page][0]);
    setText("page-description", pageTitles[page][1]);

    void refresh();
}

function initialize() {
    document.querySelectorAll("[data-page]").forEach((button) => {
        button.addEventListener(
            "click",
            () => navigate(button.dataset.page),
        );
    });

    document.querySelectorAll("[data-go]").forEach((button) => {
        button.addEventListener(
            "click",
            () => navigate(button.dataset.go),
        );
    });

    $("refresh-button").addEventListener("click", refresh);

    $("host-select").addEventListener("change", refresh);
    $("time-window").addEventListener("change", refresh);
    $("incident-filter").addEventListener("change", refresh);

    $("close-service-details").addEventListener("click", () => {
        $("service-details").hidden = true;
    });

    for (const id of ["timeline-resource", "timeline-outcome"]) {
        $(id).addEventListener("change", () => {
            state.timelineOffset = 0;
            void refresh();
        });
    }

    $("timeline-previous").addEventListener("click", () => {
        state.timelineOffset = Math.max(
            0,
            state.timelineOffset - state.timelineLimit,
        );

        void refresh();
    });

    $("timeline-next").addEventListener("click", () => {
        if (state.timelineHasMore) {
            state.timelineOffset += state.timelineLimit;
            void refresh();
        }
    });

    setInterval(() => {
        if ($("auto-refresh").checked && !document.hidden) {
            void refresh();
        }
    }, 15000);

    navigate("overview");
}

document.addEventListener("DOMContentLoaded", initialize);
