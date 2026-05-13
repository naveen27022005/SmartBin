import { apiGet, sleep } from "../api.js";
import { mountShell } from "../shell.js";
import { safeHtml } from "../utils.js";

const content = document.createElement("div");
content.innerHTML = `
  <div class="card" style="margin-top:14px;">
    <div class="card-hd"><div><h3>Analytics & Reports</h3><p>Live summary of current simulation state. Data is updated automatically from /api/state.</p></div></div>
    <div class="card-bd" style="color:var(--muted); font-size:12.5px; line-height:1.6;">
      This dashboard surfaces the generated values from the running simulation. It computes live KPIs, bin health, ML readiness, Bin-01 status and the top urgent bins.
    </div>
  </div>
  <div class="card" style="margin-top:18px;">
    <div class="card-hd"><div><h3>Simulation KPIs</h3><p>Realtime metrics from the current run.</p></div></div>
    <div class="card-bd" id="analytics-kpis" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:16px;"></div>
  </div>
  <div class="card" style="margin-top:18px;">
    <div class="card-hd"><div><h3>Bin-01 Status</h3><p>External sensor-driven bin state and ML readiness.</p></div></div>
    <div class="card-bd" id="bin01-status"></div>
  </div>
  <div class="card" style="margin-top:18px;">
    <div class="card-hd"><div><h3>Bin Health Report</h3><p>Urgency, fill/load/decay breakdown, and ML predictions.</p></div></div>
    <div class="card-bd" id="bin-report"></div>
  </div>
  <div class="card" style="margin-top:18px;">
    <div class="card-hd"><div><h3>Visual Summary</h3><p>Simple bars show how the system is trending in real time.</p></div></div>
    <div class="card-bd" id="analytics-charts"></div>
  </div>
`;

function createKpiCard(label, value, note = "") {
  return `
    <div class="kpi-card" style="padding:14px;min-height:110px;display:flex;flex-direction:column;justify-content:space-between;">
      <div style="color:var(--muted);font-size:12px;margin-bottom:10px;">${safeHtml(label)}</div>
      <div style="font-size:24px;font-weight:700;">${safeHtml(value)}</div>
      ${note ? `<div style="color:var(--muted);font-size:11px;">${safeHtml(note)}</div>` : ""}
    </div>
  `;
}

function renderBin01(b) {
  if (!b) {
    return `<div style="color:var(--muted);">Bin-01 data unavailable.</div>`;
  }

  const statusText = b.ml_active
    ? b.ml_urgent
      ? "ML urgent"
      : "ML active"
    : "ML inactive";
  const external = b.external_mode ? "External sensor" : "Simulated";

  return `
    <div style="display:grid;grid-template-columns:1fr 1fr;gap:18px;align-items:start;">
      <div style="padding:16px;border:1px solid var(--border);border-radius:14px;">
        <div style="font-size:13px;color:var(--muted);margin-bottom:10px;">Bin-01 Overview</div>
        <div style="font-size:20px;font-weight:700;">${safeHtml(b.name)}</div>
        <div style="margin-top:10px;color:var(--muted);font-size:13px;">${safeHtml(external)}</div>
        <div style="margin-top:14px;display:grid;grid-template-columns:1fr 1fr;gap:10px;">
          <div><div style="color:var(--muted);font-size:11px;">Fill</div><strong>${b.fill_percent.toFixed(1)}%</strong></div>
          <div><div style="color:var(--muted);font-size:11px;">Load</div><strong>${b.load_kg.toFixed(1)} kg</strong></div>
          <div><div style="color:var(--muted);font-size:11px;">Decay</div><strong>${b.decay_score.toFixed(2)}</strong></div>
          <div><div style="color:var(--muted);font-size:11px;">Status</div><strong>${safeHtml(statusText)}</strong></div>
        </div>
      </div>
      <div style="padding:16px;border:1px solid var(--border);border-radius:14px;">
        <div style="font-size:13px;color:var(--muted);margin-bottom:10px;">Prediction & sensor details</div>
        <div style="display:grid;gap:8px;">
          <div><span style="color:var(--muted);font-size:11px;">ML MTU</span><br><strong>${b.ml_predicted_mtu !== null ? b.ml_predicted_mtu.toFixed(1) + " min" : "—"}</strong></div>
          <div><span style="color:var(--muted);font-size:11px;">Assigned truck</span><br><strong>${b.assigned_to ? `Truck-${safeHtml(String(b.assigned_to))}` : "None"}</strong></div>
          <div><span style="color:var(--muted);font-size:11px;">Last sensor</span><br><strong>${b.sensor.ts ? safeHtml(b.sensor.ts) : "N/A"}</strong></div>
          <div><span style="color:var(--muted);font-size:11px;">Gas</span><br><strong>${b.sensor.gas_resistance_ohm !== null ? b.sensor.gas_resistance_ohm.toFixed(1) + " Ω" : "N/A"}</strong></div>
          <div><span style="color:var(--muted);font-size:11px;">Temp / Humidity</span><br><strong>${b.sensor.temperature_c !== null ? b.sensor.temperature_c.toFixed(1) + "°C" : "—"} / ${b.sensor.humidity_pct !== null ? b.sensor.humidity_pct.toFixed(1) + "%" : "—"}</strong></div>
        </div>
      </div>
    </div>
  `;
}

function renderBinReport(state) {
  const bins = state.bins;
  const urgentBins = bins.filter((b) => b.ml_active && b.ml_urgent);
  const predictedSoon = bins.filter((b) => b.ml_active && b.ml_predicted_mtu !== null && b.ml_predicted_mtu <= state.cfg.ml_dispatch_mtu && b.fill_percent >= state.cfg.fill_warn);
  const thresholdUrgent = bins.filter((b) => b.fill_percent >= state.cfg.fill_urgent || b.load_kg >= state.cfg.load_urgent || b.decay_score >= state.cfg.decay_urgent);
  const topFill = bins.slice().sort((a, b) => b.fill_percent - a.fill_percent).slice(0, 5);
  const topDecay = bins.slice().sort((a, b) => b.decay_score - a.decay_score).slice(0, 5);

  return `
    <div style="display:grid;gap:18px;">
      <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:14px;">
        ${createKpiCard("ML urgent bins", urgentBins.length, "Bins currently marked ML urgent")}
        ${createKpiCard("Predicted soon", predictedSoon.length, `MTU <= ${state.cfg.ml_dispatch_mtu}`)}
        ${createKpiCard("Threshold urgent", thresholdUrgent.length, "Fill/load/decay above hard thresholds")}
        ${createKpiCard("ML active bins", bins.filter((b) => b.ml_active).length, "Bins with full ML history")}
      </div>
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:16px;">
        <div style="padding:16px;border:1px solid var(--border);border-radius:14px;">
          <div style="font-size:13px;color:var(--muted);margin-bottom:10px;">Top bins by fill</div>
          <ol style="margin:0;padding-left:18px;color:var(--text);font-size:13px;line-height:1.6;">
            ${topFill.map((b) => `<li>${safeHtml(b.name)} — ${b.fill_percent.toFixed(1)}%</li>`).join("")}
          </ol>
        </div>
        <div style="padding:16px;border:1px solid var(--border);border-radius:14px;">
          <div style="font-size:13px;color:var(--muted);margin-bottom:10px;">Top bins by decay</div>
          <ol style="margin:0;padding-left:18px;color:var(--text);font-size:13px;line-height:1.6;">
            ${topDecay.map((b) => `<li>${safeHtml(b.name)} — ${b.decay_score.toFixed(2)}</li>`).join("")}
          </ol>
        </div>
      </div>
      <div style="padding:16px;border:1px solid var(--border);border-radius:14px;">
        <div style="font-size:13px;color:var(--muted);margin-bottom:10px;">Operational summary</div>
        <div style="display:grid;gap:8px;font-size:13px;line-height:1.6;color:var(--text);">
          <div>Total bins monitored: <strong>${bins.length}</strong></div>
          <div>Average fill: <strong>${(bins.reduce((sum, b) => sum + b.fill_percent, 0) / Math.max(1, bins.length)).toFixed(1)}%</strong></div>
          <div>Average load: <strong>${(bins.reduce((sum, b) => sum + b.load_kg, 0) / Math.max(1, bins.length)).toFixed(1)} kg</strong></div>
          <div>Average decay: <strong>${(bins.reduce((sum, b) => sum + b.decay_score, 0) / Math.max(1, bins.length)).toFixed(2)}</strong></div>
          <div>Trucks active: <strong>${state.trucks.filter((t) => t.status !== "idle").length}</strong></div>
          <div>Fleet distance: <strong>${state.trucks.reduce((sum, t) => sum + t.total_dist, 0).toFixed(1)} units</strong></div>
        </div>
      </div>
    </div>
  `;
}

function renderBar(label, value, max, color) {
  const pct = max > 0 ? Math.min(100, Math.round((value / max) * 100)) : 0;
  return `
    <div style="margin-bottom:12px;">
      <div style="display:flex;justify-content:space-between;font-size:12px;color:var(--muted);margin-bottom:6px;"><span>${safeHtml(label)}</span><strong>${value}${typeof value === 'number' ? (label.includes('%') ? '%' : '') : ''}</strong></div>
      <div style="height:12px;background:rgba(255,255,255,0.08);border-radius:999px;overflow:hidden;">
        <div style="width:${pct}%;height:100%;background:${color};border-radius:999px;"></div>
      </div>
    </div>
  `;
}

function renderCharts(state) {
  const bins = state.bins;
  const mlActive = bins.filter((b) => b.ml_active).length;
  const mlUrgent = bins.filter((b) => b.ml_active && b.ml_urgent).length;
  const predictedSoon = bins.filter((b) => b.ml_active && b.ml_predicted_mtu !== null && b.ml_predicted_mtu <= state.cfg.ml_dispatch_mtu && b.fill_percent >= state.cfg.fill_warn).length;
  const thresholdUrgent = bins.filter((b) => b.fill_percent >= state.cfg.fill_urgent || b.load_kg >= state.cfg.load_urgent || b.decay_score >= state.cfg.decay_urgent).length;
  const avgFill = bins.reduce((sum, b) => sum + b.fill_percent, 0) / Math.max(1, bins.length);
  const avgLoad = bins.reduce((sum, b) => sum + b.load_kg, 0) / Math.max(1, bins.length);
  const avgDecay = bins.reduce((sum, b) => sum + b.decay_score, 0) / Math.max(1, bins.length);
  const truckCount = state.trucks.length;

  return `
    <div style="display:grid;gap:18px;">
      <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:16px;">
        <div style="padding:16px;border:1px solid var(--border);border-radius:14px;">
          <div style="font-size:13px;color:var(--muted);margin-bottom:12px;">ML activity</div>
          ${renderBar("ML active bins", mlActive, bins.length, "#60a5fa")}
          ${renderBar("ML urgent bins", mlUrgent, bins.length, "#f43f5e")}
          ${renderBar("Predicted soon", predictedSoon, bins.length, "#fb923c")}
          ${renderBar("Threshold urgent", thresholdUrgent, bins.length, "#f59e0b")}
        </div>
        <div style="padding:16px;border:1px solid var(--border);border-radius:14px;">
          <div style="font-size:13px;color:var(--muted);margin-bottom:12px;">Average bin health</div>
          ${renderBar("Average fill %", avgFill.toFixed(1), 100, "#34d399")}
          ${renderBar("Average load kg", Number(avgLoad.toFixed(1)), state.cfg.max_bin_load || 20, "#38bdf8")}
          ${renderBar("Average decay", avgDecay.toFixed(2), 1, "#a78bfa")}
        </div>
      </div>
      <div style="padding:16px;border:1px solid var(--border);border-radius:14px;">
        <div style="font-size:13px;color:var(--muted);margin-bottom:10px;">Quick insights</div>
        <ul style="margin:0;padding-left:18px;color:var(--text);font-size:13px;line-height:1.6;">
          <li>${safeHtml(`${mlUrgent} bins are currently marked urgent by ML rules.`)}</li>
          <li>${safeHtml(`${predictedSoon} bins are predicted to need dispatch soon (MTU <= ${state.cfg.ml_dispatch_mtu}).`)}</li>
          <li>${safeHtml(`${thresholdUrgent} bins are above hard fill/load/decay thresholds.`)}</li>
          <li>${safeHtml(`Average bin fill is ${avgFill.toFixed(1)}%, average load is ${avgLoad.toFixed(1)} kg.`)}</li>
        </ul>
      </div>
    </div>
  `;
}

async function main() {
  const me = await apiGet("/api/me");
  mountShell({
    title: "Analytics & Reports",
    subtitle: "Live reports from the running smart waste simulation.",
    contentEl: content,
    adminEmail: me.email || "admin",
  });

  const kpiContainer = content.querySelector("#analytics-kpis");
  const bin01Container = content.querySelector("#bin01-status");
  const reportContainer = content.querySelector("#bin-report");

  while (true) {
    try {
      const state = await apiGet("/api/state");
      const bins = state.bins;
      const bin01 = bins.find((b) => b.id === 1);
      const avgFill = bins.reduce((sum, b) => sum + b.fill_percent, 0) / Math.max(1, bins.length);
      const avgLoad = bins.reduce((sum, b) => sum + b.load_kg, 0) / Math.max(1, bins.length);
      const avgDecay = bins.reduce((sum, b) => sum + b.decay_score, 0) / Math.max(1, bins.length);
      const mlUrgent = bins.filter((b) => b.ml_active && b.ml_urgent).length;
      const thresholdUrgent = bins.filter((b) => b.fill_percent >= state.cfg.fill_urgent || b.load_kg >= state.cfg.load_urgent || b.decay_score >= state.cfg.decay_urgent).length;
      const predictedSoon = bins.filter((b) => b.ml_active && b.ml_predicted_mtu !== null && b.ml_predicted_mtu <= state.cfg.ml_dispatch_mtu && b.fill_percent >= state.cfg.fill_warn).length;
      const mlReady = bins.filter((b) => b.ml_active).length;
      const totalDistance = state.trucks.reduce((sum, t) => sum + t.total_dist, 0);

      kpiContainer.innerHTML = `
        ${createKpiCard("Total bins", bins.length.toString())}
        ${createKpiCard("Avg fill", `${avgFill.toFixed(1)}%`, "Across all bins")}
        ${createKpiCard("Avg load", `${avgLoad.toFixed(1)} kg`, "Across all bins")}
        ${createKpiCard("Avg decay", avgDecay.toFixed(2), "Decay score 0-1")}
        ${createKpiCard("ML active bins", mlReady.toString(), "Bins with ML history")}
        ${createKpiCard("ML urgent bins", mlUrgent.toString(), "Urgent by ML rules")}
        ${createKpiCard("Predicted soon", predictedSoon.toString(), `MTU <= ${state.cfg.ml_dispatch_mtu}`)}
        ${createKpiCard("Fleet distance", `${totalDistance.toFixed(1)} units`, "Sum of truck distance")}
      `;

      bin01Container.innerHTML = renderBin01(bin01);
      reportContainer.innerHTML = renderBinReport(state);
      const chartContainer = content.querySelector("#analytics-charts");
      if (chartContainer) {
        chartContainer.innerHTML = renderCharts(state);
      }
    } catch (err) {
      content.querySelector("#analytics-kpis").innerHTML = `<div style="color:var(--bad);padding:14px;">API error: ${safeHtml(err.message)}</div>`;
      content.querySelector("#bin01-status").innerHTML = "";
      content.querySelector("#bin-report").innerHTML = "";
      content.querySelector("#analytics-charts").innerHTML = "";
    }
    await sleep(1500);
  }
}

main();

