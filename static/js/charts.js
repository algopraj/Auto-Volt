/* ═══════════════════════════════════════════════
   AUTO-VOLT — Chart.js Configurations
   ═══════════════════════════════════════════════ */

const COLORS = {
    cyan: '#00f0ff', violet: '#7c3aed', amber: '#f59e0b',
    red: '#ef4444', green: '#10b981', blue: '#3b82f6',
    cyanAlpha: 'rgba(0,240,255,0.15)', violetAlpha: 'rgba(124,58,237,0.15)',
    amberAlpha: 'rgba(245,158,11,0.15)', redAlpha: 'rgba(239,68,68,0.15)',
    greenAlpha: 'rgba(16,185,129,0.15)', blueAlpha: 'rgba(59,130,246,0.15)',
};

const MACHINE_COLORS = [COLORS.cyan, COLORS.violet, COLORS.amber, COLORS.green];
const MACHINE_COLORS_ALPHA = [COLORS.cyanAlpha, COLORS.violetAlpha, COLORS.amberAlpha, COLORS.greenAlpha];

Chart.defaults.color = '#8b8fb0';
Chart.defaults.font.family = "'Inter', sans-serif";
Chart.defaults.plugins.legend.labels.usePointStyle = true;
Chart.defaults.plugins.legend.labels.pointStyle = 'circle';

let pieEnergyChart = null, pieWasteChart = null, hourlyChart = null, dailyChart = null;

function createPieChart(canvasId, labels, data, colors) {
    const ctx = document.getElementById(canvasId);
    if (!ctx) return null;
    return new Chart(ctx, {
        type: 'doughnut',
        data: {
            labels: labels,
            datasets: [{
                data: data,
                backgroundColor: colors || MACHINE_COLORS_ALPHA,
                borderColor: colors ? colors.map(c => c) : MACHINE_COLORS,
                borderWidth: 2, hoverBorderWidth: 3,
                hoverOffset: 8
            }]
        },
        options: {
            responsive: true, maintainAspectRatio: false,
            cutout: '65%',
            plugins: {
                legend: { position: 'bottom', labels: { padding: 16, font: { size: 12 } } },
                tooltip: {
                    backgroundColor: 'rgba(6,6,15,0.9)', borderColor: 'rgba(100,120,255,0.2)',
                    borderWidth: 1, padding: 12, titleFont: { weight: '600' },
                    callbacks: { label: ctx => ` ${ctx.label}: ${ctx.parsed.toLocaleString()} kWh (${((ctx.parsed / ctx.dataset.data.reduce((a,b)=>a+b,0)) * 100).toFixed(1)}%)` }
                }
            }
        }
    });
}

function createLineChart(canvasId, labels, datasets, yLabel) {
    const ctx = document.getElementById(canvasId);
    if (!ctx) return null;
    return new Chart(ctx, {
        type: 'line',
        data: { labels, datasets },
        options: {
            responsive: true, maintainAspectRatio: false,
            interaction: { mode: 'index', intersect: false },
            scales: {
                x: { grid: { color: 'rgba(255,255,255,0.03)' }, ticks: { font: { size: 11 } } },
                y: { grid: { color: 'rgba(255,255,255,0.05)' }, ticks: { font: { size: 11 } }, title: { display: true, text: yLabel || '', color: '#5a5e80' } }
            },
            plugins: {
                legend: { labels: { padding: 16, font: { size: 12 } } },
                tooltip: { backgroundColor: 'rgba(6,6,15,0.9)', borderColor: 'rgba(100,120,255,0.2)', borderWidth: 1, padding: 12 }
            },
            elements: { point: { radius: 2, hoverRadius: 5 }, line: { tension: 0.35, borderWidth: 2 } }
        }
    });
}

function createBarChart(canvasId, labels, datasets, yLabel) {
    const ctx = document.getElementById(canvasId);
    if (!ctx) return null;
    return new Chart(ctx, {
        type: 'bar',
        data: { labels, datasets },
        options: {
            responsive: true, maintainAspectRatio: false,
            scales: {
                x: { grid: { display: false }, ticks: { font: { size: 11 } } },
                y: { grid: { color: 'rgba(255,255,255,0.05)' }, ticks: { font: { size: 11 } }, title: { display: true, text: yLabel || '', color: '#5a5e80' } }
            },
            plugins: {
                legend: { labels: { padding: 16, font: { size: 12 } } },
                tooltip: { backgroundColor: 'rgba(6,6,15,0.9)', borderColor: 'rgba(100,120,255,0.2)', borderWidth: 1, padding: 12 }
            }
        }
    });
}
