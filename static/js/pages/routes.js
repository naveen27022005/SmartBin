import { apiGet, sleep } from "../api.js";
import { mountShell } from "../shell.js";
import { createSimMap } from "../map-view.js";
import { pickStatus } from "../utils.js";

const content = document.createElement("div");
content.innerHTML = `
  <div class="grid" style="margin-top:14px;">
    <div class="card">
      <div class="card-hd"><div><h3>Live route view</h3><p>Truck movement from Python sim</p></div></div>
      <div class="card-bd"><div id="map" class="map"></div></div>
    </div>
    <div class="card">
      <div class="card-hd"><div><h3>Algorithm config (read-only)</h3><p>Current values from \`CFG\`</p></div></div>
      <div class="card-bd" id="cfg"></div>
    </div>
  </div>
`;

async function main() {
  const me = await apiGet("/api/me");
  mountShell({
    title: "Route Optimization",
    subtitle: "Dispatching and rerouting are performed by `Simulation.check_dispatch()` + `check_new_urgent()`.",
    contentEl: content,
    adminEmail: me.email || "admin",
  });

  const map = createSimMap(content.querySelector("#map"), { zoom: 13 });
  const cfgEl = content.querySelector("#cfg");

  while (true) {
    const s = await apiGet("/api/state");
    const bins = s.bins.map((b) => ({ ...b, status: pickStatus(b) }));
    map.upsertBins(bins);
    map.upsertTrucks(s.trucks);
    cfgEl.innerHTML = `
      <div class="kpi">
        <div class="box"><div class="k">Dispatch threshold</div><div class="v">${s.cfg.dispatch_threshold}</div></div>
        <div class="box"><div class="k">Max trucks</div><div class="v">${s.cfg.max_trucks}</div></div>
        <div class="box"><div class="k">Truck capacity</div><div class="v">${s.cfg.truck_capacity} kg</div></div>
        <div class="box"><div class="k">ML dispatch MTU</div><div class="v">${s.cfg.ml_dispatch_mtu} mins</div></div>
        <div class="box"><div class="k">On-way radius</div><div class="v">${s.cfg.onway_radius}</div></div>
        <div class="box"><div class="k">Urgent thresholds</div><div class="v">${s.cfg.fill_urgent}% / ${s.cfg.load_urgent}kg / ${s.cfg.decay_urgent}</div></div>
      </div>
    `;
    await sleep(1000);
  }
}

main();

