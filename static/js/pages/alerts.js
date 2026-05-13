import { apiGet, sleep } from "../api.js";
import { mountShell } from "../shell.js";
import { safeHtml } from "../utils.js";

const content = document.createElement("div");
content.innerHTML = `
  <div class="card" style="margin-top:14px;">
    <div class="card-hd"><div><h3>Event log</h3><p>From Simulation.log</p></div></div>
    <div class="card-bd" id="log"></div>
  </div>
`;

async function main() {
  const me = await apiGet("/api/me");
  mountShell({
    title: "Alerts",
    subtitle: "Using the simulation’s event log as the alert stream.",
    contentEl: content,
    adminEmail: me.email || "admin",
  });

  const log = content.querySelector("#log");
  while (true) {
    const s = await apiGet("/api/state");
    log.innerHTML = s.log
      .slice(0, 20)
      .map(
        (l) => `
      <div style="padding:10px;border:1px solid var(--border);border-radius:12px;background:rgba(255,255,255,.03);margin-bottom:10px;color:var(--muted);font-size:12px;">
        ${safeHtml(l)}
      </div>
    `
      )
      .join("");
    await sleep(1000);
  }
}

main();

