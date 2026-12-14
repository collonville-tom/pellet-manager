(function () {
    'use strict';

    function smoothCenteredSeries(values, halfWindow) {
        return values.map((val, idx) => {
            if (val === null || val === undefined) {
                return null;
            }
            const start = Math.max(0, idx - halfWindow);
            const end = Math.min(values.length - 1, idx + halfWindow);
            let sum = 0;
            let count = 0;
            for (let i = start; i <= end; i++) {
                if (values[i] !== null && values[i] !== undefined) {
                    sum += values[i];
                    count += 1;
                }
            }
            return count > 0 ? Number((sum / count).toFixed(3)) : null;
        });
    }

    function buildLineDatasets(rawSeriesList) {
        return rawSeriesList.map((series) => ({
            label: series.label,
            data: smoothCenteredSeries(series.data, 3),
            rawData: series.data,
            borderColor: series.color,
            backgroundColor: series.color,
            borderWidth: 2,
            cubicInterpolationMode: 'monotone',
            tension: 0.4,
            fill: false,
            pointRadius: 0,
            pointHoverRadius: 4,
            spanGaps: true,
        }));
    }

    function buildXScaleConfig() {
        return {
            ticks: {
                autoSkip: false,
                maxRotation: 0,
                callback: function (value) {
                    const label = this.getLabelForValue(value);
                    if (label && label.startsWith('01 ')) {
                        const month = label.slice(3);
                        return month.charAt(0).toUpperCase() + month.slice(1);
                    }
                    return null;
                },
            },
            grid: { display: false },
        };
    }

    function buildTooltipLabelCallback(formatValue) {
        return function (context) {
            const rawValue = context.dataset.rawData[context.dataIndex];
            const value = rawValue !== null && rawValue !== undefined ? rawValue : context.parsed.y;
            if (value === null || value === undefined) {
                return null;
            }
            return `${context.dataset.label} : ${formatValue(value)}`;
        };
    }

    function createSeasonalChart(canvas, config) {
        const yScale = { title: { display: true, text: config.yTitle } };
        if (config.beginAtZero) {
            yScale.beginAtZero = true;
        }
        return new Chart(canvas, {
            type: 'line',
            data: { labels: config.labels, datasets: buildLineDatasets(config.datasets) },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                interaction: { mode: 'index', intersect: false },
                plugins: {
                    legend: { position: 'top', onClick: config.onLegendClick },
                    tooltip: { callbacks: { label: buildTooltipLabelCallback(config.formatValue) } },
                },
                scales: { x: buildXScaleConfig(), y: yScale },
            },
        });
    }

    function createVisibilityController(charts) {
        function setSeasonVisibility(index, visible) {
            charts.forEach((chart) => {
                chart.setDatasetVisibility(index, visible);
                chart.update();
            });
            const toggle = document.querySelector(`.season-toggle[data-season-index="${index}"]`);
            if (toggle) {
                toggle.checked = visible;
            }
        }
        function onLegendClick(event, legendItem, legend) {
            const index = legendItem.datasetIndex;
            setSeasonVisibility(index, !legend.chart.isDatasetVisible(index));
        }
        return { setSeasonVisibility, onLegendClick };
    }

    function bindSeasonToggles(setSeasonVisibility) {
        document.querySelectorAll('.season-toggle').forEach((toggle) => {
            toggle.addEventListener('change', function () {
                const index = Number(this.dataset.seasonIndex);
                if (!Number.isNaN(index)) {
                    setSeasonVisibility(index, this.checked);
                }
            });
        });
    }

    function initSeasonalDashboard() {
        const dataElement = document.getElementById('seasonal-consumption-data');
        const consumptionCanvas = document.getElementById('seasonalConsumptionChart');
        const weatherCanvas = document.getElementById('seasonalWeatherChart');
        if (!dataElement || !consumptionCanvas || typeof Chart === 'undefined') {
            return;
        }
        const payload = JSON.parse(dataElement.textContent);
        const charts = [];
        const { setSeasonVisibility, onLegendClick } = createVisibilityController(charts);

        charts.push(createSeasonalChart(consumptionCanvas, {
            labels: payload.labels,
            datasets: payload.datasets || [],
            yTitle: 'Sacs / jour (moyenne 7 j)',
            beginAtZero: true,
            formatValue: (v) => `${v.toFixed(2)} sac(s)/jour`,
            onLegendClick: onLegendClick,
        }));
        if (weatherCanvas && Array.isArray(payload.weather_datasets) && payload.weather_datasets.length > 0) {
            charts.push(createSeasonalChart(weatherCanvas, {
                labels: payload.labels,
                datasets: payload.weather_datasets,
                yTitle: 'Température (°C, moyenne 7 j)',
                beginAtZero: false,
                formatValue: (v) => `${v.toFixed(1)} °C`,
                onLegendClick: onLegendClick,
            }));
        }
        bindSeasonToggles(setSeasonVisibility);
    }

    initSeasonalDashboard();
})();
