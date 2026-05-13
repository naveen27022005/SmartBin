import { apiGet } from "../api.js";
import { mountShell } from "../shell.js";

const content = document.createElement("div");
content.innerHTML = `
  <div class="card" style="margin-top:14px;">
    <div class="card-hd"><div><h3>Settings</h3><p>Shows active thresholds from Python CFG</p></div></div>
    <div class="card-bd" id="cfg"></div>
  </div>
`;

async function main() {
  const me = await apiGet("/api/me");
  mountShell({
    title: "Settings",
    subtitle: "Read-only display of CFG in this version (next: update endpoints).",
    contentEl: content,
    adminEmail: me.email || "admin",
  });

  const s = await apiGet("/api/state");
  content.querySelector("#cfg").innerHTML = `
    <div class="kpi">
      <div class="box"><div class="k">Fill urgent</div><div class="v">${s.cfg.fill_urgent}%</div></div>
      <div class="box"><div class="k">Fill warn</div><div class="v">${s.cfg.fill_warn}%</div></div>
      <div class="box"><div class="k">Load urgent</div><div class="v">${s.cfg.load_urgent} kg</div></div>
      <div class="box"><div class="k">Decay urgent</div><div class="v">${s.cfg.decay_urgent}</div></div>
      <div class="box"><div class="k">Dispatch threshold</div><div class="v">${s.cfg.dispatch_threshold} bins</div></div>
      <div class="box"><div class="k">ML dispatch MTU</div><div class="v">${s.cfg.ml_dispatch_mtu} mins</div></div>
    </div>
  `;
}

main();

