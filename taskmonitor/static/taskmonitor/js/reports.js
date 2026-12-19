/*
 * Loading of reports into their containers
 *
**/

'use strict';

/** Load a report into its container. Show an error if that fails. */
async function loadReport(containerId, url, render) {
    const container = document.getElementById(containerId);
    try {
        const response = await fetch(url);
        if (!response.ok) {
            throw new Error(`${response.status} ${response.statusText}: ${response.url}`);
        }
        await render(response, container);
    } catch (error) {
        const message = document.createElement('p');
        message.className = 'text-danger';
        message.textContent = error;
        container.replaceChildren(message);
    }
}

/** Load a report and show it as chart. */
function loadChart(containerId, url, buildOptions) {
    return loadReport(containerId, url, async (response, container) => {
        const report = await response.json();
        const chart = Highcharts.chart(container, buildOptions(report.data));

        // Highcharts only follows the window size, but not e.g. the sidebar
        new ResizeObserver(() => chart.reflow()).observe(container);
    });
}

/** Load a report and show it as table. */
function loadTable(containerId, url) {
    return loadReport(containerId, url, async (response, container) => {
        container.innerHTML = await response.text();
    });
}
