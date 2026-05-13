import { apiGet, sleep } from "../api.js";
import { mountShell } from "../shell.js";
import { pickStatus, safeHtml, statusTag } from "../utils.js";
import { openModal } from "../ui.js";

const content = document.createElement("div");
content.innerHTML = `
  <div class="card" style="margin-top:14px;">
    <div class="card-hd">
      <div>
        <h3>Bin management</h3>
        <p>Live values from Python sim + ML prediction</p>
      </div>
    </div>
    <div class="card-bd">
      <div class="controls">
        <div class="control">
          <label>Status</label>
          <select id="filter-status" class="select">
            <option value="all">All</option>
            <option value="urgent">Urgent</option>
            <option value="normal">Normal</option>
          </select>
        </div>
        <div class="control" style="min-width:260px;">
          <label>Search</label>
          <input id="filter-search" class="input" placeholder="Search by bin name / ID" />
        </div>
      </div>

      <div style="margin-top:12px; overflow:auto;">
        <table class="table" id="bins-table">
          <thead>
            <tr>
              <th>Bin</th>
              <th>Fill</th>
              <th>Load</th>
              <th>Decay</th>
              <th>Status</th>
              <th>Pred MTU</th>
              <th>Assigned truck</th>
              <th>Priority</th>
              <th></th>
            </tr>
          </thead>
          <tbody></tbody>
        </table>
      </div>
    </div>
  </div>
`;

function openBin(b) {
  const body = `
    <div class="kpi">
      <div class="box"><div class="k">Fill</div><div class="v">${b.fill_percent.toFixed(0)}%</div></div>
      <div class="box"><div class="k">Load</div><div class="v">${b.load_kg.toFixed(1)} kg</div></div>
      <div class="box"><div class="k">Decay</div><div class="v">${b.decay_score.toFixed(2)}</div></div>
      <div class="box"><div class="k">Gas resistance</div><div class="v">${typeof b.sensor?.gas_resistance_ohm === "number" ? `${b.sensor.gas_resistance_ohm.toFixed(0)} Ω` : "—"}</div></div>
      <div class="box"><div class="k">Distance</div><div class="v">${typeof b.sensor?.distance_mm === "number" ? `${b.sensor.distance_mm.toFixed(0)} mm` : "—"}</div></div>
      <div class="box"><div class="k">ML active</div><div class="v">${b.ml_active ? "Yes" : "No"}</div></div>
      <div class="box"><div class="k">ML urgent</div><div class="v">${b.ml_urgent ? "Yes" : "No"}</div></div>
      <div class="box"><div class="k">Pred MTU</div><div class="v">${b.ml_predicted_mtu ?? "—"} min</div></div>
    </div>
    <div style="margin-top:12px; color:var(--muted); font-size:12px; line-height:1.6;">
      <div><strong style="color:var(--text);">Assigned truck:</strong> ${b.assigned_to ?? "—"}</div>
      <div><strong style="color:var(--text);">Priority:</strong> ${b.priority.toFixed(2)}</div>
      <div><strong style="color:var(--text);">Collected:</strong> ${b.times_collected} times</div>
      <div><strong style="color:var(--text);">Hours since collection:</strong> ${b.hours_since_collection.toFixed(2)}</div>
    </div>
  `;
  openModal({
    title: `${safeHtml(b.name)} (B-${String(b.id).padStart(2, "0")})`,
    subtitle: `Live readings from simulation10.py`,
    bodyHtml: body,
  });
}

async function main() {
  const me = await apiGet("/api/me");
  mountShell({
    title: "Bin Management",
    subtitle: "Realtime bins from the Python simulation + ML minutes-to-urgent.",
    contentEl: content,
    adminEmail: me.email || "admin",
  });

  const tbody = content.querySelector("#bins-table tbody");
  const statusSel = content.querySelector("#filter-status");
  const searchInp = content.querySelector("#filter-search");

  let lastBins = [];

  function render() {
    const st = statusSel.value;
    const q = (searchInp.value || "").trim().toLowerCase();

    const filtered = lastBins.filter((b) => {
      const urgent = b.status === "ml_urgent";
      if (st === "urgent" && !urgent) return false;
      if (st === "normal" && b.status !== "normal") return false;
      if (q) {
        const hay = `${b.name} B-${String(b.id).padStart(2, "0")}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    tbody.innerHTML = filtered
      .map(
        (b) => `
        <tr data-id="${safeHtml(String(b.id))}">
          <td><strong>${safeHtml(b.name)}</strong><div style="color:var(--muted); font-size:12px;">B-${String(b.id).padStart(2, "0")}</div></td>
          <td>${b.fill_percent.toFixed(0)}%</td>
          <td>${b.load_kg.toFixed(1)} kg</td>
          <td>${b.decay_score.toFixed(2)}</td>
          <td>${statusTag(b.status)}</td>
          <td><span class="pill">${safeHtml(String(b.ml_predicted_mtu ?? "—"))}</span></td>
          <td>${b.assigned_to ? `<span class="pill">Truck-${safeHtml(String(b.assigned_to))}</span>` : "—"}</td>
          <td>${b.priority.toFixed(2)}</td>
          <td><button class="btn" data-open="${safeHtml(String(b.id))}">Open</button></td>
        </tr>
      `
      )
      .join("");
  }

  tbody.addEventListener("click", (e) => {
    const btn = e.target.closest("button[data-open]");
    if (!btn) return;
    const id = Number(btn.getAttribute("data-open"));
    const b = lastBins.find((x) => x.id === id);
    if (b) openBin(b);
  });
  statusSel.addEventListener("change", render);
  searchInp.addEventListener("input", render);

  const focus = sessionStorage.getItem("focus_bin_id");
  if (focus) sessionStorage.removeItem("focus_bin_id");

  while (true) {
    const state = await apiGet("/api/state");
    lastBins = state.bins
      .map((b) => ({ ...b, status: pickStatus(b) }))
      .sort((a, b) => (b.priority ?? 0) - (a.priority ?? 0));
    render();

    if (focus) {
      const b = lastBins.find((x) => String(x.id) === String(focus));
      if (b) openBin(b);
    }

    await sleep(1000);
  }
}

main();

