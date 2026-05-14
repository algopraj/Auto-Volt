/* ═══════════════════════════════════════════════
   AUTO-VOLT — Dashboard Application Logic
   ═══════════════════════════════════════════════ */

const API = '';
let machines = [];

async function fetchJSON(url) {
    const res = await fetch(API + url);
    if (!res.ok) throw new Error(`API error: ${res.status}`);
    return res.json();
}

// ── Initialize ──
document.addEventListener('DOMContentLoaded', async () => {
    try {
        await loadAIStatus();
        machines = await fetchJSON('/api/machines');
        populateSelects();
        await Promise.all([loadOverview(), loadMachineCards(), loadCharts(), loadPredictions(), loadAnalysis()]);
    } catch (e) { console.error('Init error:', e); }
});

async function refreshAll() {
    try {
        await Promise.all([loadOverview(), loadMachineCards(), loadCharts(), loadPredictions(), loadAnalysis()]);
    } catch(e) { console.error('Refresh error:', e); }
}

// ── AI Status ──
async function loadAIStatus() {
    try {
        const s = await fetchJSON('/api/ai/status');
        document.getElementById('ai-engine-label').textContent = s.gemini_available ? 'Gemini AI Online' : 'Local AI Engine';
    } catch(e) { document.getElementById('ai-engine-label').textContent = 'System Online'; }
}

// ── Populate Selects ──
function populateSelects() {
    ['hourly-machine-select','daily-machine-select'].forEach(id => {
        const sel = document.getElementById(id);
        if (!sel) return;
        sel.innerHTML = '';
        machines.forEach(m => {
            const opt = document.createElement('option');
            opt.value = m.id; opt.textContent = m.name;
            sel.appendChild(opt);
        });
    });
}

// ── KPI Overview ──
async function loadOverview() {
    const data = await fetchJSON('/api/factory/overview?hours=168');
    setText('kpi-total-energy', Number(data.total_energy_kwh).toLocaleString());
    setText('kpi-current-power', Number(data.current_total_power_kw).toFixed(1));
    setText('kpi-waste-pct', data.waste_percentage + '%');
    setText('kpi-eff-value', (data.overall_efficiency * 100).toFixed(1) + '%');
    setText('kpi-overload-count', data.total_overloads);
    setText('kpi-idle-pct', data.idle_percentage + '%');
}

function setText(id, val) { const el = document.getElementById(id); if (el) el.textContent = val; }

// ── Machine Cards ──
async function loadMachineCards() {
    const current = await fetchJSON('/api/energy/current');
    const grid = document.getElementById('machine-grid');
    if (!grid) return;
    const iconColors = { cnc: COLORS.cyan, welding: COLORS.violet, press: COLORS.amber, paint: COLORS.green };
    const iconBgs = { cnc: COLORS.cyanAlpha, welding: COLORS.violetAlpha, press: COLORS.amberAlpha, paint: COLORS.greenAlpha };
    const iconSvgs = {
        cnc: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="3"/><path d="M12 1v4M12 19v4M4.22 4.22l2.83 2.83M16.95 16.95l2.83 2.83M1 12h4M19 12h4"/></svg>',
        welding: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M14.7 6.3a1 1 0 000 1.4l1.6 1.6a1 1 0 001.4 0l3.77-3.77a6 6 0 01-7.94 7.94l-6.91 6.91a2.12 2.12 0 01-3-3l6.91-6.91a6 6 0 017.94-7.94l-3.76 3.76z"/></svg>',
        press: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="2" y="6" width="20" height="12" rx="2"/><path d="M12 2v4M12 18v4M6 12h12"/></svg>',
        paint: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M19 3H5a2 2 0 00-2 2v4a2 2 0 002 2h14a2 2 0 002-2V5a2 2 0 00-2-2z"/><path d="M12 11v6M8 21h8"/></svg>'
    };

    grid.innerHTML = current.map(r => {
        const t = r.machine_type;
        const loadPct = ((r.power_kw / r.max_power_kw) * 100).toFixed(0);
        const statusClass = r.is_overloaded ? 'danger' : loadPct > 70 ? 'warning' : 'ok';
        const statusText = r.is_overloaded ? 'OVERLOADED' : r.is_idle ? 'IDLE' : 'OPERATING';
        return `<div class="machine-card">
            <div class="machine-card-header">
                <div class="machine-card-icon" style="background:${iconBgs[t]};color:${iconColors[t]}">${iconSvgs[t]||''}</div>
                <div><div class="machine-card-name">${r.machine_name}</div><div class="machine-card-type">${t}</div></div>
            </div>
            <div class="machine-card-stats">
                <div class="mc-stat"><div class="mc-stat-val" style="color:${iconColors[t]}">${r.power_kw.toFixed(1)} kW</div><div class="mc-stat-lbl">Current Power</div></div>
                <div class="mc-stat"><div class="mc-stat-val">${loadPct}%</div><div class="mc-stat-lbl">Load</div></div>
                <div class="mc-stat"><div class="mc-stat-val">${r.temperature_c.toFixed(0)}°C</div><div class="mc-stat-lbl">Temperature</div></div>
                <div class="mc-stat"><div class="mc-stat-val">${r.power_factor.toFixed(2)}</div><div class="mc-stat-lbl">Power Factor</div></div>
            </div>
            <div class="mc-status ${statusClass}"><span class="status-dot" style="background:${statusClass==='ok'?COLORS.green:statusClass==='warning'?COLORS.amber:COLORS.red}"></span>${statusText}</div>
        </div>`;
    }).join('');
}

// ── Charts ──
async function loadCharts() {
    await loadPieCharts();
    await loadHourlyChart();
    await loadDailyChart();
}

async function loadPieCharts() {
    const data = await fetchJSON('/api/charts/comparison');
    const labels = data.map(d => d.name);
    const energyData = data.map(d => d.total_energy_kwh);
    const wasteData = data.map(d => d.total_waste_kwh);

    if (pieEnergyChart) pieEnergyChart.destroy();
    if (pieWasteChart) pieWasteChart.destroy();
    pieEnergyChart = createPieChart('chart-pie-energy', labels, energyData);
    pieWasteChart = createPieChart('chart-pie-waste', labels, wasteData, [COLORS.redAlpha, COLORS.amberAlpha, COLORS.violetAlpha, COLORS.blueAlpha].slice(0, data.length));
}

async function loadHourlyChart() {
    const sel = document.getElementById('hourly-machine-select');
    const machineId = sel ? sel.value : 1;
    const data = await fetchJSON(`/api/charts/hourly/${machineId}`);
    const labels = data.profile.map(p => p.label);

    if (hourlyChart) hourlyChart.destroy();
    hourlyChart = createLineChart('chart-hourly', labels, [
        { label: 'Avg Power (kW)', data: data.profile.map(p => p.avg_power_kw), borderColor: COLORS.cyan, backgroundColor: COLORS.cyanAlpha, fill: true },
        { label: 'Max Power (kW)', data: data.profile.map(p => p.max_power_kw), borderColor: COLORS.red, backgroundColor: 'transparent', borderDash: [5,5] },
        { label: 'Waste (kWh)', data: data.profile.map(p => p.total_waste_kwh), borderColor: COLORS.amber, backgroundColor: COLORS.amberAlpha, fill: true }
    ], 'kW / kWh');
}

async function loadDailyChart() {
    const sel = document.getElementById('daily-machine-select');
    const machineId = sel ? sel.value : 1;
    const data = await fetchJSON(`/api/charts/daily/${machineId}`);
    const labels = data.trend.map(d => d.date.slice(5));

    if (dailyChart) dailyChart.destroy();
    dailyChart = createLineChart('chart-daily', labels, [
        { label: 'Energy (kWh)', data: data.trend.map(d => d.energy_kwh), borderColor: COLORS.cyan, backgroundColor: COLORS.cyanAlpha, fill: true },
        { label: 'Waste (kWh)', data: data.trend.map(d => d.waste_kwh), borderColor: COLORS.red, backgroundColor: COLORS.redAlpha, fill: true },
        { label: 'Peak Power (kW)', data: data.trend.map(d => d.peak_power_kw), borderColor: COLORS.violet, backgroundColor: 'transparent' }
    ], 'kWh / kW');
}

// ── Predictions ──
async function loadPredictions() {
    await loadOverloadPredictions();
    await loadSpikePredictions();
}

async function loadOverloadPredictions() {
    const el = document.getElementById('overload-list');
    try {
        const data = await fetchJSON('/api/predictions/all-overloads');
        let items = [];
        for (const [name, preds] of Object.entries(data)) {
            preds.forEach(p => items.push({...p, machine: name}));
        }
        items.sort((a,b) => b.overload_probability - a.overload_probability);
        if (items.length === 0) { el.innerHTML = '<p class="no-data">No overload risks detected in the next 24 hours</p>'; return; }
        el.innerHTML = items.slice(0, 8).map(p => `
            <div class="pred-item ${p.severity}">
                <span class="pred-badge ${p.severity}">${p.severity}</span>
                <div><div class="pred-desc">${p.machine}: ${p.description}</div>
                <div class="pred-meta">Probability: ${(p.overload_probability*100).toFixed(0)}% | Predicted: ${p.predicted_power_kw} kW</div></div>
            </div>`).join('');
    } catch(e) { el.innerHTML = '<p class="no-data">Unable to load predictions</p>'; }
}

async function loadSpikePredictions() {
    const el = document.getElementById('spike-list');
    try {
        const data = await fetchJSON('/api/predictions/all-spikes');
        let items = [];
        for (const [name, spikes] of Object.entries(data)) {
            spikes.forEach(s => items.push({...s, machine: name}));
        }
        items.sort((a,b) => b.predicted_power_kw - a.predicted_power_kw);
        if (items.length === 0) { el.innerHTML = '<p class="no-data">No energy spikes predicted in the next 48 hours</p>'; return; }
        el.innerHTML = items.slice(0, 8).map(s => `
            <div class="pred-item ${s.severity}">
                <span class="pred-badge ${s.severity}">${s.severity}</span>
                <div><div class="pred-desc">${s.machine}: ${s.description}</div>
                <div class="pred-meta">Confidence: ${(s.confidence*100).toFixed(0)}% | Normal: ${s.normal_avg_kw} kW</div></div>
            </div>`).join('');
    } catch(e) { el.innerHTML = '<p class="no-data">Unable to load spike predictions</p>'; }
}

// ── Analysis ──
async function loadAnalysis() {
    const grid = document.getElementById('analysis-grid');
    if (!grid || !machines.length) return;

    const cards = await Promise.all(machines.map(async m => {
        try {
            const [eff, waste, idle] = await Promise.all([
                fetchJSON(`/api/analysis/efficiency/${m.id}`),
                fetchJSON(`/api/analysis/wastage/${m.id}`),
                fetchJSON(`/api/analysis/idle/${m.id}`)
            ]);
            const effPct = (eff.overall_efficiency * 100).toFixed(1);
            const effClass = effPct >= 80 ? 'good' : effPct >= 60 ? 'warn' : 'bad';
            const barClass = effPct >= 70 ? 'good' : 'warn';
            return `<div class="analysis-card">
                <div class="analysis-card-title">${m.name}</div>
                <div class="analysis-row"><span class="analysis-lbl">Efficiency</span><span class="analysis-val ${effClass}">${effPct}%</span></div>
                <div class="analysis-row"><span class="analysis-lbl">Power Factor</span><span class="analysis-val">${eff.power_factor.toFixed(2)}</span></div>
                <div class="analysis-row"><span class="analysis-lbl">Utilization</span><span class="analysis-val">${(eff.utilization_rate*100).toFixed(0)}%</span></div>
                <div class="analysis-row"><span class="analysis-lbl">Waste</span><span class="analysis-val bad">${waste.total_waste_kwh} kWh</span></div>
                <div class="analysis-row"><span class="analysis-lbl">Idle Energy</span><span class="analysis-val warn">${idle.total_idle_energy_kwh} kWh</span></div>
                <div class="analysis-row"><span class="analysis-lbl">Savings Potential</span><span class="analysis-val good">$${idle.potential_savings_cost.toFixed(0)}</span></div>
                <div class="eff-bar-wrap">
                    <div class="eff-bar"><div class="eff-bar-fill ${barClass}" style="width:${effPct}%"></div></div>
                    <div class="eff-label"><span>0%</span><span>Performance</span><span>100%</span></div>
                </div>
            </div>`;
        } catch(e) { return `<div class="analysis-card"><div class="analysis-card-title">${m.name}</div><p class="no-data">No data</p></div>`; }
    }));
    grid.innerHTML = cards.join('');
}

// ── Chat ──
async function sendChat() {
    const input = document.getElementById('chat-input');
    const msg = input.value.trim();
    if (!msg) return;
    input.value = '';

    const container = document.getElementById('chat-messages');
    container.innerHTML += `<div class="chat-msg user"><div class="msg-avatar">You</div><div class="msg-body">${escapeHtml(msg)}</div></div>`;
    container.innerHTML += `<div class="chat-msg ai" id="ai-loading"><div class="msg-avatar">AI</div><div class="msg-body">Analyzing...</div></div>`;
    container.scrollTop = container.scrollHeight;

    try {
        const res = await fetch('/api/ai/chat', {
            method: 'POST', headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({ message: msg })
        });
        const data = await res.json();
        const loadingEl = document.getElementById('ai-loading');
        if (loadingEl) loadingEl.remove();

        const formatted = data.response.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>').replace(/\n/g, '<br>');
        container.innerHTML += `<div class="chat-msg ai"><div class="msg-avatar">AI</div><div class="msg-body">${formatted}<div style="margin-top:6px;font-size:10px;color:#5a5e80;">Source: ${data.source} | ${data.model}</div></div></div>`;
    } catch(e) {
        const loadingEl = document.getElementById('ai-loading');
        if (loadingEl) loadingEl.remove();
        container.innerHTML += `<div class="chat-msg ai"><div class="msg-avatar">AI</div><div class="msg-body" style="border-color:rgba(239,68,68,0.2)">Error connecting to AI engine.</div></div>`;
    }
    container.scrollTop = container.scrollHeight;
}

function escapeHtml(str) {
    const div = document.createElement('div');
    div.textContent = str;
    return div.innerHTML;
}

// ══════════════════════════════════════════════
//  REAL-TIME ALERT SYSTEM
//  Polls /api/alerts every 10s and shows/hides
//  toast notifications based on power thresholds
// ══════════════════════════════════════════════

let activeAlerts = {};       // Track currently displayed alerts by machine_type
let alertPollingId = null;

const ALERT_SVG = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>';

async function checkAlerts() {
    const container = document.getElementById('alert-container');
    if (!container) return;

    try {
        const data = await fetchJSON('/api/alerts');
        const currentMachineTypes = new Set();

        // Show new alerts or update existing
        data.alerts.forEach(alert => {
            currentMachineTypes.add(alert.machine_type);

            if (activeAlerts[alert.machine_type]) {
                // Update power value on existing toast
                const existing = document.getElementById(`alert-${alert.machine_type}`);
                if (existing) {
                    const powerEl = existing.querySelector('.alert-power');
                    if (powerEl) powerEl.textContent = alert.current_power_kw + ' kW';
                }
            } else {
                // Create new toast
                const toast = document.createElement('div');
                toast.className = 'alert-toast';
                toast.id = `alert-${alert.machine_type}`;
                toast.innerHTML = `
                    <div class="alert-icon">${ALERT_SVG}</div>
                    <div class="alert-body">
                        <div class="alert-title">
                            <span class="alert-live"></span>
                            OVERLOAD — ${alert.machine_name}
                        </div>
                        <div class="alert-desc">
                            Power at <span class="alert-power">${alert.current_power_kw} kW</span>
                            — exceeds <span class="alert-threshold">${alert.threshold_kw} kW</span> limit
                            (+${alert.excess_pct}% over threshold)
                        </div>
                    </div>`;
                container.appendChild(toast);
                activeAlerts[alert.machine_type] = true;
            }
        });

        // Dismiss alerts for machines back to normal
        Object.keys(activeAlerts).forEach(type => {
            if (!currentMachineTypes.has(type)) {
                const toast = document.getElementById(`alert-${type}`);
                if (toast) {
                    toast.classList.add('dismissing');
                    setTimeout(() => { toast.remove(); }, 400);
                }
                delete activeAlerts[type];
            }
        });

    } catch (e) {
        console.error('Alert check failed:', e);
    }
}

// Start polling when page loads
document.addEventListener('DOMContentLoaded', () => {
    // Initial check after 2 seconds (let main data load first)
    setTimeout(checkAlerts, 2000);
    // Then poll every 10 seconds
    alertPollingId = setInterval(checkAlerts, 10000);
});
