const NAV = [
  { href: "/dashboard", label: "Dashboard", icon: "🏙️" },
  { href: "/bins", label: "Bin Management", icon: "🗑️" },
  { href: "/trucks", label: "Truck Management", icon: "🚚" },
  { href: "/routes", label: "Route Optimization", icon: "🧭" },
  { href: "/ml", label: "ML Predictions", icon: "🧠" },
  { href: "/analytics", label: "Analytics & Reports", icon: "📊" },
  { href: "/alerts", label: "Alerts", icon: "🚨" },
  { href: "/settings", label: "Settings", icon: "⚙️" },
];

function activePath() {
  return (location.pathname || "/dashboard").toLowerCase();
}

export function mountShell({ title, subtitle, contentEl, adminEmail = "admin" }) {
  const root = document.getElementById("app");
  if (!root) throw new Error("Missing #app");
  const active = activePath();

  root.innerHTML = `
    <div class="app">
      <aside class="sidebar">
        <a class="brand" href="/dashboard">
          <div class="brand-badge">SW</div>
          <div>
            <h1>Smart Waste Admin</h1>
            <p>Coimbatore • live simulation</p>
          </div>
        </a>

        <nav class="nav">
          ${NAV.map(
            (n) => `
              <a href="${n.href}" class="${active === n.href ? "active" : ""}">
                <span class="icon" aria-hidden="true">${n.icon}</span>
                <span>${n.label}</span>
              </a>
            `
          ).join("")}
        </nav>

        <div class="sidebar-footer">
          <form method="post" action="/logout" style="width:100%;">
            <button class="btn danger" style="width:100%;" type="submit">Logout</button>
          </form>
        </div>
      </aside>

      <main class="main">
        <div class="topbar">
          <div class="title">
            <h2>${title}</h2>
            <p>${subtitle || ""}</p>
          </div>
          <div class="right">
            <span class="pill"><span class="status-dot"></span>Live</span>
            <span class="pill">${adminEmail}</span>
          </div>
        </div>

        <div id="page-content"></div>
      </main>
    </div>
  `;

  const page = root.querySelector("#page-content");
  page.appendChild(contentEl);
}

