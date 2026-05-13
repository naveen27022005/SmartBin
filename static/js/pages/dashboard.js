import { apiGet, sleep } from "../api.js";
import { mountShell } from "../shell.js";
import { pickStatus, safeHtml } from "../utils.js";
import { createSimMap } from "../map-view.js";

console.log("dashboard module loaded");
const appRoot = document.getElementById("app");
if (appRoot) {
  appRoot.innerHTML = `
    <div class="login-wrap">
      <div class="login">
        <div class="hd">
          <h2>Loading dashboard…</h2>
          <p style="color:var(--muted);">Starting the dashboard UI now.</p>
        </div>
      </div>
    </div>
  `;
}

window.addEventListener("error", (event) => {
  const target = document.getElementById("app");
  if (!target) return;
  target.innerHTML = `
    <div class="login-wrap">
      <div class="login">
        <div class="hd">
          <h2>Dashboard error</h2>
          <p style="color:var(--bad);">${safeHtml(String(event.message))}</p>
        </div>
      </div>
    </div>
  `;
});

window.addEventListener("unhandledrejection", (event) => {
  const target = document.getElementById("app");
  if (!target) return;
  const reason = event.reason ? String(event.reason) : "Unknown error";
  target.innerHTML = `
    <div class="login-wrap">
      <div class="login">
        <div class="hd">
          <h2>Dashboard error</h2>
          <p style="color:var(--bad);">${safeHtml(reason)}</p>
        </div>
      </div>
    </div>
  `;
});

const content = document.createElement("div");
content.innerHTML = `
  <div class="banner hidden" id="alert-banner">
    <div>
      <strong id="banner-title">Alert</strong><br/>
      <span id="banner-sub">—</span>
    </div>
    <a class="btn primary" id="banner-cta" href="/bins">View</a>
  </div>

  <div class="card bin-value-card" style="margin-top:14px;">
    <div class="card-hd">
      <div>
        <h3>Primary Bin Fill Level</h3>
        <p>Real-time value from the single smart bin sensor.</p>
      </div>
    </div>
    <div class="card-bd bin-value-card-body">
      <div class="bin-value-left">
        <div class="bin-value-large" id="bin-value-large">—%</div>
        <div class="bin-value-note">Live sensor feed with decay, load, truck assignment and collection time.</div>
      </div>
      <div class="bin-value-details">
        <div class="detail-item"><span>Fill</span><strong id="bin-value-pct">—%</strong></div>
        <div class="detail-item"><span>Load</span><strong id="bin-value-weight">— kg</strong></div>
        <div class="detail-item"><span>Decay</span><strong id="bin-value-decay">—</strong></div>
        <div class="detail-item"><span>Status</span><strong id="bin-value-status">—</strong></div>
        <div class="detail-item"><span>Truck assigned</span><strong id="bin-value-truck">—</strong></div>
        <div class="detail-item"><span>Since collection</span><strong id="bin-value-time">— h</strong></div>
      </div>
    </div>
  </div>

  <div class="grid-4" style="margin-top:14px;">
    <div class="card"><div class="card-bd stat"><div class="label">Total bins</div><div class="value" id="kpi-total">—</div><div class="sub">Fixed: 20</div></div></div>
    <div class="card"><div class="card-bd stat"><div class="label">Urgent bins</div><div class="value" id="kpi-urgent">—</div><div class="sub">ML urgent or threshold</div></div></div>
    <div class="card"><div class="card-bd stat"><div class="label">Trucks active</div><div class="value" id="kpi-trucks">—</div><div class="sub">From simulation</div></div></div>
    <div class="card"><div class="card-bd stat"><div class="label">Collections</div><div class="value" id="kpi-collections">—</div><div class="sub">Total collected events</div></div></div>
  </div>

  <div class="card" style="margin-top:14px;">
    <div class="card-hd">
      <div>
        <h3>Simulation status</h3>
        <p>Live Python simulation state and log correlation.</p>
      </div>
      <span class="pill" id="sim-status-pill">Waiting for state…</span>
    </div>
    <div class="card-bd">
      <div class="grid-4" style="grid-template-columns: repeat(4, 1fr); gap:12px;">
        <div class="box"><div class="k">Sim time</div><div class="v" id="sim-time">—</div></div>
        <div class="box"><div class="k">Status</div><div class="v" id="sim-paused">—</div></div>
        <div class="box"><div class="k">ML active</div><div class="v" id="sim-ml-enabled">—</div></div>
        <div class="box"><div class="k">Log count</div><div class="v" id="sim-log-count">—</div></div>
      </div>
    </div>
  </div>

  <div class="card" style="margin-top:14px;">
    <div class="card-hd">
      <div>
        <h3>Python Matplotlib snapshot</h3>
        <p>Live snapshot rendered from the backend simulation.</p>
      </div>
      <span class="pill live" id="snapshot-status">Live</span>
    </div>
    <div class="card-bd">
      <img id="sim-snapshot" src="/api/sim-snapshot" alt="Simulation snapshot" style="width:100%;border-radius:16px;max-height:420px;object-fit:contain;background:#081222;border:1px solid rgba(255,255,255,.08);" />
    </div>
  </div>

  <div class="grid" style="margin-top:14px;">
    <div class="card">
      <div class="card-hd">
        <div>
          <h3>Live map view</h3>
          <p>Bins + trucks</p>
        </div>
        <span class="pill" id="kpi-avg-fill">Avg fill: —</span>
      </div>
      <div class="card-bd"><div id="map" class="map"></div></div>
    </div>

    <div class="card">
      <div class="card-hd">
        <div>
          <h3>Event log</h3>
          <p>Latest simulation events</p>
        </div>
        <a class="btn" href="/alerts">Open</a>
      </div>
      <div class="card-bd"><div id="log"></div></div>
    </div>
  </div>
`;

async function main() {
  const me = await apiGet("/api/me");
  mountShell({
    title: "Dashboard",
    subtitle: "City overview — driven by your Python simulation.",
    contentEl: content,
    adminEmail: me.email || "admin",
  });

  const map = (() => {
    try {
      return createSimMap(content.querySelector("#map"), {
        zoom: 14,
        onBinClick: (id) => {
          sessionStorage.setItem("focus_bin_id", String(id));
          location.href = "/bins";
        },
      });
    } catch (err) {
      console.warn("Map initialization failed:", err);
      const mapContainer = content.querySelector("#map");
      if (mapContainer) {
        mapContainer.innerHTML = `<div style="padding:24px;color:var(--muted);">Map unavailable. Refresh the page or check browser console.</div>`;
      }
      return {
        upsertBins() {},
        upsertTrucks() {},
      };
    }
  })();
  const snapshot = content.querySelector("#sim-snapshot");

  while (true) {
    try {
      const state = await apiGet("/api/state");
      const bins = state.bins.map((b) => ({ ...b, status: pickStatus(b) }));
      const trucks = state.trucks;

      content.querySelector("#kpi-total").textContent = String(state.kpis.total_bins);
      content.querySelector("#kpi-urgent").textContent = String(state.kpis.urgent_bins);
      content.querySelector("#kpi-trucks").textContent = String(state.kpis.trucks_active);
      content.querySelector("#kpi-collections").textContent = String(state.kpis.collections_total);
      content.querySelector("#kpi-avg-fill").textContent = `Avg fill: ${state.kpis.avg_fill.toFixed(0)}%`;
      const mainBin = bins[0];
      if (mainBin) {
        const assignedTruck = trucks.find((t) => String(t.id) === String(mainBin.assigned_to));
        const statusLabel = mainBin.status === "ml_urgent" ? "Urgent" : "Normal";
        content.querySelector("#bin-value-large").textContent = `${mainBin.fill_percent.toFixed(0)}%`;
        content.querySelector("#bin-value-pct").textContent = `${mainBin.fill_percent.toFixed(0)}%`;
        content.querySelector("#bin-value-weight").textContent = `${mainBin.load_kg?.toFixed(1) ?? "—"} kg`;
        content.querySelector("#bin-value-decay").textContent = `${mainBin.decay_score?.toFixed(2) ?? "—"}`;
        content.querySelector("#bin-value-status").textContent = statusLabel;
        content.querySelector("#bin-value-truck").textContent = assignedTruck ? assignedTruck.name : "None";
        content.querySelector("#bin-value-time").textContent = `${mainBin.hours_since_collection?.toFixed(1) ?? "—"} h`;
      }
      content.querySelector("#sim-time").textContent = `${Math.floor(state.meta.sim_time)}s`;
      content.querySelector("#sim-paused").textContent = state.meta.paused ? "Paused" : "Running";
      content.querySelector("#sim-ml-enabled").textContent = state.meta.ml_enabled ? "Yes" : "No";
      content.querySelector("#sim-log-count").textContent = String(state.log.length);
      content.querySelector("#sim-status-pill").textContent = state.meta.paused ? "Paused" : "Running";

      map.upsertBins(bins);
      map.upsertTrucks(trucks);
      if (snapshot) {
        snapshot.src = `/api/sim-snapshot?ts=${Date.now()}`;
        const statusEl = content.querySelector("#snapshot-status");
        if (statusEl) {
          statusEl.textContent = `Updated ${new Date().toLocaleTimeString()}`;
        }
      }

      const urgent = bins
        .filter((b) => b.status === "ml_urgent")
        .sort((a, b) => (b.priority ?? 0) - (a.priority ?? 0))[0];

      const banner = content.querySelector("#alert-banner");
      if (urgent) {
        banner.classList.remove("hidden");
        content.querySelector("#banner-title").textContent = `Urgent: ${urgent.name}`;
        content.querySelector("#banner-sub").textContent = `Fill ${urgent.fill_percent.toFixed(0)}% • Load ${urgent.load_kg.toFixed(1)}kg • Decay ${urgent.decay_score.toFixed(2)} • MTU ${urgent.ml_predicted_mtu ?? "—"}`;
      } else {
        banner.classList.add("hidden");
      }

      const log = state.log.slice(0, 10).map((l) => `
        <div style="padding:10px;border:1px solid var(--border);border-radius:12px;background:rgba(255,255,255,.03);margin-bottom:10px;color:var(--muted);font-size:12px;">
          ${safeHtml(l)}
        </div>
      `).join("");
      content.querySelector("#log").innerHTML = log || `<div style="color:var(--muted);">No events yet.</div>`;
    } catch (e) {
      content.querySelector("#log").innerHTML = `<div style="color:var(--bad);">API error: ${safeHtml(e.message)}</div>`;
    }
    await sleep(500); // Update every 500ms for smoother feel
  }
}

main();

