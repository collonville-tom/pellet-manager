(function () {
    'use strict';

    function formatWindowLabel(days) {
        return `${days} ${days > 1 ? 'jours' : 'jour'}`;
    }

    function resolveSmoothingHalfWindow(windowDays) {
        if (windowDays <= 1) {
            return 0;
        }
        return Math.min(3, Math.floor((windowDays - 1) / 2));
    }

    function computeRollingSeries(preambleCounts, dailyCounts, windowDays) {
        const realDays = Array.isArray(preambleCounts) ? preambleCounts.slice() : [];
        return dailyCounts.map((count) => {
            if (count === null || count === undefined) {
                return null;
            }
            realDays.push(count);
            const start = Math.max(0, realDays.length - windowDays);
            let sum = 0;
            for (let i = start; i < realDays.length; i++) {
                sum += realDays[i];
            }
            return Number((sum / windowDays).toFixed(2));
        });
    }

    function smoothCenteredSeries(values, halfWindow) {
        if (halfWindow <= 0) {
            return values.slice();
        }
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

    const CURRENT_SEASON_WIDTH = 3.5;
    const PAST_SEASON_WIDTH = 1.75;
    const DEFAULT_SEASON_WIDTH = 2;
    const PAST_SEASON_ALPHA = 0.35;

    function hexToRgba(hexColor, alpha) {
        if (typeof hexColor !== 'string' || !/^#[0-9a-fA-F]{6}$/.test(hexColor)) {
            return hexColor;
        }
        const r = Number.parseInt(hexColor.slice(1, 3), 16);
        const g = Number.parseInt(hexColor.slice(3, 5), 16);
        const b = Number.parseInt(hexColor.slice(5, 7), 16);
        return `rgba(${r}, ${g}, ${b}, ${alpha})`;
    }

    function resolveSeriesStyle(series, hasCurrentSeason) {
        if (!hasCurrentSeason) {
            return { color: series.color, borderWidth: DEFAULT_SEASON_WIDTH, order: 1 };
        }
        if (series.is_current) {
            return { color: series.color, borderWidth: CURRENT_SEASON_WIDTH, order: 0 };
        }
        return {
            color: hexToRgba(series.color, PAST_SEASON_ALPHA),
            borderWidth: PAST_SEASON_WIDTH,
            order: 1,
        };
    }

    function buildLineDatasets(rawSeriesList, halfWindow, tension) {
        const hasCurrentSeason = rawSeriesList.some((series) => Boolean(series.is_current));
        return rawSeriesList.map((series) => {
            const style = resolveSeriesStyle(series, hasCurrentSeason);
            return {
                label: series.label,
                data: smoothCenteredSeries(series.data, halfWindow),
                rawData: series.data,
                dailyCounts: series.daily_counts || null,
                preambleCounts: series.preamble_counts || null,
                borderColor: style.color,
                backgroundColor: style.color,
                borderWidth: style.borderWidth,
                order: style.order,
                cubicInterpolationMode: 'monotone',
                tension: tension,
                fill: false,
                pointRadius: 0,
                pointHoverRadius: 4,
                spanGaps: true,
            };
        });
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
            data: {
                labels: config.labels,
                datasets: buildLineDatasets(config.datasets, config.halfWindow, config.tension),
            },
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

    function syncWindowUrlParam(windowDays) {
        if (!window.history || typeof window.history.replaceState !== 'function') {
            return;
        }
        const url = new URL(window.location.href);
        url.searchParams.set('window', String(windowDays));
        window.history.replaceState(null, '', url.toString());
    }

    function updateWindowLabels(windowDays) {
        const formatted = formatWindowLabel(windowDays);
        const valueEl = document.getElementById('rollingWindowValue');
        const titleEl = document.getElementById('consumptionWindowTitle');
        if (valueEl) {
            valueEl.textContent = formatted;
        }
        if (titleEl) {
            titleEl.textContent = `moyenne glissante ${formatted}`;
        }
    }

    function updateConsumptionChartWindow(chart, windowDays) {
        const halfWindow = resolveSmoothingHalfWindow(windowDays);
        const tension = windowDays <= 1 ? 0 : 0.4;
        chart.data.datasets.forEach((dataset) => {
            if (!Array.isArray(dataset.dailyCounts)) {
                return;
            }
            const rolling = computeRollingSeries(dataset.preambleCounts, dataset.dailyCounts, windowDays);
            dataset.rawData = rolling;
            dataset.data = smoothCenteredSeries(rolling, halfWindow);
            dataset.tension = tension;
        });
        chart.options.scales.y.title.text = `Sacs / jour (moyenne ${windowDays} j)`;
        updateWindowLabels(windowDays);
        chart.update('none');
    }

    function bindWindowSlider(consumptionChart, minWindow, maxWindow) {
        const slider = document.getElementById('rollingWindowSlider');
        if (!slider) {
            return;
        }
        slider.addEventListener('input', function () {
            const parsed = Number.parseInt(this.value, 10);
            if (Number.isNaN(parsed) || parsed < minWindow || parsed > maxWindow) {
                return;
            }
            updateConsumptionChartWindow(consumptionChart, parsed);
            syncWindowUrlParam(parsed);
        });
    }

    function buildConsumptionChartConfig(payload, initialWindow, onLegendClick) {
        return {
            labels: payload.labels,
            datasets: payload.datasets || [],
            halfWindow: resolveSmoothingHalfWindow(initialWindow),
            tension: initialWindow <= 1 ? 0 : 0.4,
            yTitle: `Sacs / jour (moyenne ${initialWindow} j)`,
            beginAtZero: true,
            formatValue: (v) => `${v.toFixed(2)} sac(s)/jour`,
            onLegendClick: onLegendClick,
        };
    }

    function buildWeatherChartConfig(payload, onLegendClick) {
        return {
            labels: payload.labels,
            datasets: payload.weather_datasets,
            halfWindow: 3,
            tension: 0.4,
            yTitle: 'Température (°C, moyenne 7 j)',
            beginAtZero: false,
            formatValue: (v) => `${v.toFixed(1)} °C`,
            onLegendClick: onLegendClick,
        };
    }

    function initSeasonalDashboard() {
        const dataElement = document.getElementById('seasonal-consumption-data');
        const consumptionCanvas = document.getElementById('seasonalConsumptionChart');
        const weatherCanvas = document.getElementById('seasonalWeatherChart');
        if (!dataElement || !consumptionCanvas || typeof Chart === 'undefined') {
            return;
        }
        const payload = JSON.parse(dataElement.textContent);
        const initialWindow = payload.window_days || 7;
        const charts = [];
        const { setSeasonVisibility, onLegendClick } = createVisibilityController(charts);

        const consumptionChart = createSeasonalChart(
            consumptionCanvas,
            buildConsumptionChartConfig(payload, initialWindow, onLegendClick)
        );
        charts.push(consumptionChart);
        if (weatherCanvas && Array.isArray(payload.weather_datasets) && payload.weather_datasets.length > 0) {
            charts.push(createSeasonalChart(weatherCanvas, buildWeatherChartConfig(payload, onLegendClick)));
        }
        bindSeasonToggles(setSeasonVisibility);
        bindWindowSlider(consumptionChart, payload.window_min || 1, payload.window_max || 30);
    }

    initSeasonalDashboard();
})();
