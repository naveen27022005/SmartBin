import { apiGet, sleep } from "../api.js";
import { mountShell } from "../shell.js";
import { safeHtml } from "../utils.js";
import { createSimMap } from "../map-view.js";

const content = document.createElement("div");
content.innerHTML = `
  <!-- Summary KPI Panel -->
  <div class="truck-summary-grid" style="margin-top:14px;">
    <div class="kpi-card">
      <div class="kpi-icon">🚚</div>
      <div class="kpi-content">
        <div class="kpi-label">Total Trucks</div>
        <div class="kpi-value" id="kpi-total">—</div>
      </div>
    </div>
    <div class="kpi-card">
      <div class="kpi-icon">⚡</div>
      <div class="kpi-content">
        <div class="kpi-label">Active Trucks</div>
        <div class="kpi-value" id="kpi-active">—</div>
      </div>
    </div>
    <div class="kpi-card">
      <div class="kpi-icon">🔋</div>
      <div class="kpi-content">
        <div class="kpi-label">Idle Trucks</div>
        <div class="kpi-value" id="kpi-idle">—</div>
      </div>
    </div>
    <div class="kpi-card">
      <div class="kpi-icon">🚨</div>
      <div class="kpi-content">
        <div class="kpi-label">Urgent Bins</div>
        <div class="kpi-value" id="kpi-urgent">—</div>
      </div>
    </div>
    <div class="kpi-card">
      <div class="kpi-icon">🛣️</div>
      <div class="kpi-content">
        <div class="kpi-label">Fleet distance</div>
        <div class="kpi-value" id="kpi-distance">— units</div>
      </div>
    </div>
    <div class="kpi-card">
      <div class="kpi-icon">💚</div>
      <div class="kpi-content">
        <div class="kpi-label">Fuel Saved</div>
        <div class="kpi-value" id="kpi-fuel">— L</div>
      </div>
    </div>
  </div>

  <!-- Live Map Section -->
  <div class="card" style="margin-top:20px;">
    <div class="card-hd">
      <div>
        <h3>Live Fleet Map</h3>
        <p>Real-time truck and bin locations</p>
      </div>
      <span class="pill live">Live</span>
    </div>
    <div class="card-bd" style="padding:0;">
      <div id="fleet-map" style="height:420px;border-radius:12px;overflow:hidden;"></div>
    </div>
  </div>

  <!-- Alerts Section -->
  <div class="card" style="margin-top:20px;">
    <div class="card-hd">
      <div>
        <h3>Real-Time Alerts</h3>
        <p>Active warnings and notifications</p>
      </div>
    </div>
    <div class="card-bd" id="alerts-panel" style="max-height:200px;overflow-y:auto;">
      <div style="color:var(--muted);text-align:center;">No active alerts</div>
    </div>
  </div>

  <!-- Truck Cards Grid -->
  <div style="margin-top:20px;">
    <h3 style="margin-bottom:14px;font-size:16px;">Fleet Status</h3>
    <div class="truck-cards-grid" id="truck-cards"></div>
  </div>
`;

function getTruckStatusColor(status) {
  switch (status) {
    case "idle":
      return "#3b82f6"; // Blue
    case "collecting":
      return "#10b981"; // Green
    case "moving":
      return "#f59e0b"; // Amber
    case "returning":
      return "#f59e0b"; // Amber
    default:
      return "#6b7280"; // Gray
  }
}

function getTruckStatusIcon(status) {
  switch (status) {
    case "idle":
      return "⏸️";
    case "collecting":
      return "📦";
    case "moving":
      return "🚀";
    case "returning":
      return "🏠";
    default:
      return "❓";
  }
}

function truckCard(t) {
  const pct = Math.round((t.load_kg / t.capacity_kg) * 100);
  const isCritical = pct >= 85;
  const statusColor = getTruckStatusColor(t.status);
  const statusIcon = getTruckStatusIcon(t.status);

  return `
    <div class="truck-card ${isCritical ? "critical" : ""}" style="border-color:${statusColor}33;">
      <div class="truck-card-header" style="border-bottom-color:${statusColor}33;">
        <div class="truck-name-section">
          <div class="truck-icon" style="background:${statusColor}33;color:${statusColor};">
            ${statusIcon} ${safeHtml(t.name)}
          </div>
          <div class="truck-status-badge" style="background:${statusColor};color:white;">
            ${safeHtml(t.status).toUpperCase()}
          </div>
        </div>
        <div class="truck-distance" title="Total simulation distance (map units)">
          <span style="font-size:11px;color:var(--muted);">Distance covered</span>
          <strong>${t.total_dist.toFixed(1)} units</strong>
        </div>
      </div>

      <div class="truck-card-body">
        <div class="load-section">
          <div class="load-header">
            <span style="color:var(--muted);font-size:12px;">Load Capacity</span>
            <span style="font-weight:700;">${t.load_kg.toFixed(1)} / ${t.capacity_kg.toFixed(0)} kg (${pct}%)</span>
          </div>
          <div class="progress-bar-container">
            <div class="progress-bar" style="width:${pct}%;background:${statusColor};${isCritical ? "animation:pulse-critical 1s infinite;" : ""}"></div>
          </div>
          ${isCritical ? '<div class="alert-text">⚠️ Near capacity</div>' : ""}
        </div>

        <div class="truck-details" style="display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:12px;">
          <div class="detail-box">
            <span style="color:var(--muted);font-size:11px;">Target Bin</span>
            <strong style="color:var(--text);font-size:14px;">${t.target ? "B-" + String(t.target).padStart(2, "0") : "—"}</strong>
          </div>
          <div class="detail-box">
            <span style="color:var(--muted);font-size:11px;">Route Length</span>
            <strong style="color:var(--text);font-size:14px;">${t.route?.length || 0} bins</strong>
          </div>
        </div>

        ${t.route && t.route.length ? `
          <div class="route-display">
            <span style="color:var(--muted);font-size:11px;display:block;margin-bottom:6px;">Upcoming Route</span>
            <div style="display:flex;gap:4px;flex-wrap:wrap;">
              ${t.route.slice(0, 5).map((b) => `<span class="route-tag">B-${String(b).padStart(2, "0")}</span>`).join("")}
              ${t.route.length > 5 ? `<span class="route-tag">+${t.route.length - 5}</span>` : ""}
            </div>
          </div>
        ` : ""}
      </div>
    </div>
  `;
}

async function main() {
  const me = await apiGet("/api/me");
  mountShell({
    title: "Truck Management",
    subtitle: "Smart city fleet command center — Real-time truck monitoring and route optimization",
    contentEl: content,
    adminEmail: me.email || "admin",
  });

  const truckCardsContainer = content.querySelector("#truck-cards");
  const alertsPanel = content.querySelector("#alerts-panel");
  let mapInstance = null;

  // Initialize map
  try {
    mapInstance = createSimMap(content.querySelector("#fleet-map"), {
      zoom: 14,
      onBinClick: (id) => {
        console.log("Clicked bin", id);
      },
    });
  } catch (err) {
    console.warn("Map init failed:", err);
  }

  while (true) {
    try {
      const state = await apiGet("/api/state");
      const trucks = state.trucks;
      const bins = state.bins;
      const urgent = bins.filter((b) => b.fill_percent >= 80 || b.load_kg >= 15 || b.decay_score >= 0.6);

      // Update KPIs
      document.querySelector("#kpi-total").textContent = String(trucks.length);
      document.querySelector("#kpi-active").textContent = String(trucks.filter((t) => t.status !== "idle").length);
      document.querySelector("#kpi-idle").textContent = String(trucks.filter((t) => t.status === "idle").length);
      document.querySelector("#kpi-urgent").textContent = String(urgent.length);
      const fleetDistance = trucks.reduce((sum, t) => sum + t.total_dist, 0);
      document.querySelector("#kpi-distance").textContent = fleetDistance.toFixed(1);
      document.querySelector("#kpi-fuel").textContent = (fleetDistance * 0.08).toFixed(1);

      // Render truck cards
      truckCardsContainer.innerHTML = trucks.length
        ? trucks.map(truckCard).join("")
        : '<div style="color:var(--muted);text-align:center;padding:20px;">No trucks in fleet</div>';

      // Update map
      if (mapInstance) {
        mapInstance.upsertBins(bins);
        mapInstance.upsertTrucks(trucks);
      }

      // Update alerts
      const alerts = [];
      trucks.forEach((t) => {
        const pct = (t.load_kg / t.capacity_kg) * 100;
        if (pct >= 85) {
          alerts.push(`⚠️ <strong>${safeHtml(t.name)}</strong> is near capacity (${pct.toFixed(0)}%)`);
        }
        if (pct >= 95) {
          alerts.push(`🚨 <strong>${safeHtml(t.name)}</strong> CRITICAL - Immediate return required!`);
        }
      });

      if (alerts.length) {
        alertsPanel.innerHTML = alerts
          .map((a) => `<div style="padding:10px;border-left:3px solid #ff6b6b;background:rgba(255,107,107,0.1);margin-bottom:8px;color:var(--text);font-size:12px;">${a}</div>`)
          .join("");
      } else {
        alertsPanel.innerHTML = '<div style="color:var(--muted);text-align:center;padding:20px;">✅ All systems operational</div>';
      }
    } catch (e) {
      console.error("API error:", e);
    }

    await sleep(1000);
  }
}

main();

