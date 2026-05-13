import { apiGet, sleep } from "../api.js";
import { mountShell } from "../shell.js";
import { safeHtml } from "../utils.js";

const content = document.createElement("div");
content.innerHTML = `
  <div class="card" style="margin-top:14px;">
    <div class="card-hd">
      <div>
        <h3>ML predictions</h3>
        <p>Minutes-to-urgent from your RandomForest model (pkl)</p>
      </div>
    </div>
    <div class="card-bd" style="overflow:auto;">
      <table class="table">
        <thead>
          <tr>
            <th>Bin</th><th>Fill</th><th>Load</th><th>Decay</th><th>ML active</th><th>ML urgent</th><th>Pred MTU</th>
          </tr>
        </thead>
        <tbody id="rows"></tbody>
      </table>
    </div>
  </div>
`;

async function main() {
  const me = await apiGet("/api/me");
  mountShell({
    title: "ML Predictions",
    subtitle: "Live MTU predictions used by the simulation to dispatch proactively.",
    contentEl: content,
    adminEmail: me.email || "admin",
  });

  const rows = content.querySelector("#rows");
  while (true) {
    const s = await apiGet("/api/state");
    rows.innerHTML = s.bins
      .slice()
      .sort((a, b) => (a.ml_predicted_mtu ?? 999) - (b.ml_predicted_mtu ?? 999))
      .map(
        (b) => `
        <tr>
          <td><strong>${safeHtml(b.name)}</strong><div style="color:var(--muted); font-size:12px;">B-${String(b.id).padStart(2,"0")}</div></td>
          <td>${b.fill_percent.toFixed(0)}%</td>
          <td>${b.load_kg.toFixed(1)} kg</td>
          <td>${b.decay_score.toFixed(2)}</td>
          <td>${b.ml_active ? "Yes" : "No"}</td>
          <td>${b.ml_urgent ? "Yes" : "No"}</td>
          <td><span class="pill">${safeHtml(String(b.ml_predicted_mtu ?? "—"))}</span></td>
        </tr>
      `
      )
      .join("");
    await sleep(1000);
  }
}

main();

