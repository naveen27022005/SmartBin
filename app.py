import base64
import os
import threading
import time
from dataclasses import dataclass
from io import BytesIO
from typing import Any, Dict, Optional

import warnings
from flask import Flask, jsonify, redirect, render_template, request, session, url_for, send_file

# Ensure headless matplotlib usage even if imported elsewhere
os.environ.setdefault("MPLBACKEND", "Agg")

import simulation10  # noqa: E402

try:
    import matplotlib.pyplot as plt
    MATPLOTLIB_AVAILABLE = True
except Exception:
    plt = None
    MATPLOTLIB_AVAILABLE = False

_BLANK_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8Xw8AAn8B9ErHbd8AAAAASUVORK5CYII="
)

warnings.filterwarnings("ignore", category=UserWarning)


def _bin_to_dict(b: "simulation10.Bin") -> Dict[str, Any]:
    return {
        "id": b.id,
        "name": b.name,
        "x": b.x,
        "y": b.y,
        "fill_percent": float(b.fill),
        "load_kg": float(b.load),
        "decay_score": float(b.decay),
        "location_type": int(getattr(b, "location_type", 1)),
        "waste_type": int(getattr(b, "waste_type", 2)),
        "assigned_to": b.assigned_to,
        "ml_active": bool(getattr(b, "ml_active", False)),
        "ml_urgent": bool(getattr(b, "ml_urgent", False)),
        "ml_predicted_mtu": getattr(b, "ml_predicted_mtu", None),
        "priority": float(b.priority()),
        "color": b.color(),
        "times_collected": int(getattr(b, "times_collected", 0)),
        "times_collected_today": int(getattr(b, "times_collected_today", 0)),
        "hours_since_collection": float(getattr(b, "hours_since_collection", 0.0)),
        # Optional raw sensor fields (present when Bin is externally driven)
        "external_mode": bool(getattr(b, "external_mode", False)),
        "sensor": {
            "ts": getattr(b, "last_external_reading_ts", None),
            "distance_mm": getattr(b, "sensor_distance_mm", None),
            "gas_resistance_ohm": getattr(b, "sensor_gas_ohm", None),
            "temperature_c": getattr(b, "sensor_temp_c", None),
            "humidity_pct": getattr(b, "sensor_humidity_pct", None),
            "load_g": getattr(b, "sensor_load_g", None),
        },
    }


def _truck_to_dict(t: "simulation10.Truck") -> Dict[str, Any]:
    return {
        "id": t.id,
        "name": t.name,
        "x": float(t.x),
        "y": float(t.y),
        "load_kg": float(t.load),
        "capacity_kg": float(simulation10.CFG["TRUCK_CAPACITY"]),
        "status": t.status,
        "route": list(t.route),
        "target": t.target,
        "total_dist": float(getattr(t, "total_dist", 0.0)),
        "partial_note": getattr(t, "partial_note", ""),
        "color": t.color,
    }


def _render_simulation_image(sim: "simulation10.Simulation") -> bytes:
    if not MATPLOTLIB_AVAILABLE:
        return _BLANK_PNG

    fig, ax = plt.subplots(figsize=(10, 5), dpi=100, facecolor="#07101d")
    ax.set_facecolor("#07101d")
    ax.set_xlim(-0.5, 12.5)
    ax.set_ylim(-0.5, 11.5)
    ax.set_aspect("equal")
    ax.grid(True, color="#1a3a5c", linestyle="--", linewidth=0.6, alpha=0.4)
    ax.set_title("Live simulation snapshot", color="#ffffff", pad=10, fontsize=12)
    ax.tick_params(colors="#9fb1d8")
    ax.set_xticks([])
    ax.set_yticks([])

    # Depot marker
    ax.plot(simulation10.DEPOT["x"], simulation10.DEPOT["y"], "*", color="#ffd700", markersize=16, markeredgecolor="#ffffff")
    ax.text(simulation10.DEPOT["x"], simulation10.DEPOT["y"] - 0.6, "DEPOT", ha="center", color="#ffd700", fontsize=8)

    # Bins
    for b in sim.bins:
        ax.add_patch(plt.Rectangle((b.x - 0.22, b.y - 0.22), 0.44, 0.44,
                                   color=b.color(), edgecolor="#ffffff33", linewidth=1.0))
        ax.text(b.x, b.y + 0.38, b.name, ha="center", color="#ffffff", fontsize=6)
        ax.text(b.x, b.y - 0.38, f"{int(b.fill)}%", ha="center", color="#d0d8f0", fontsize=6)

    # Trucks
    for t in sim.trucks:
        ax.plot(t.x, t.y, "o", color=t.color, markersize=12, markeredgecolor="#ffffff")
        ax.text(t.x, t.y + 0.4, t.name, ha="center", color="#ffffff", fontsize=7)

    # Side summary
    summary = [
        f"Sim time: {int(sim.sim_time)}s",
        f"Status: {'Paused' if sim.paused else 'Running'}",
        f"ML enabled: {'Yes' if sim.ml_enabled else 'No'}",
        f"Trucks: {len(sim.trucks)}",
        f"Collections: {sim.total_collected}",
    ]
    fig.text(0.73, 0.73, "\n".join(summary), color="#d0d8f0", fontsize=9, family="monospace",
             bbox=dict(facecolor="#0b1220", alpha=0.7, boxstyle="round,pad=0.4"))

    buf = BytesIO()
    fig.savefig(buf, format="png", bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close(fig)
    buf.seek(0)
    return buf.read()


@dataclass
class SimulationManager:
    sim: "simulation10.Simulation"
    lock: threading.Lock
    thread: Optional[threading.Thread] = None
    running: bool = False
    last_tick_ts: float = 0.0

    def start(self) -> None:
        if self.thread and self.thread.is_alive():
            return
        self.running = True
        self.last_tick_ts = time.time()
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def stop(self) -> None:
        self.running = False

    def _run(self) -> None:
        # Run sim at ~30fps equivalent dt clamp (same as your animation loop)
        while self.running:
            now = time.time()
            dt = now - self.last_tick_ts
            self.last_tick_ts = now
            dt = min(dt, 0.05)
            with self.lock:
                self.sim.update(dt)
            time.sleep(0.033)

    def snapshot(self) -> Dict[str, Any]:
        with self.lock:
            bins = [_bin_to_dict(b) for b in self.sim.bins]
            trucks = [_truck_to_dict(t) for t in self.sim.trucks]
            urgent = [b for b in bins if b["ml_active"] and b["ml_urgent"]]
            avg_fill = sum(b["fill_percent"] for b in bins) / max(1, len(bins))
            return {
                "meta": {
                    "sim_time": float(self.sim.sim_time),
                    "paused": bool(self.sim.paused),
                    "ml_enabled": bool(self.sim.ml_enabled),
                },
                "cfg": {
                    "fill_urgent": float(simulation10.CFG["FILL_URGENT"]),
                    "fill_warn": float(simulation10.CFG["FILL_WARN"]),
                    "load_urgent": float(simulation10.CFG["LOAD_URGENT"]),
                    "decay_urgent": float(simulation10.CFG["DECAY_URGENT"]),
                    "dispatch_threshold": int(simulation10.CFG["DISPATCH_THRESHOLD"]),
                    "max_trucks": int(simulation10.CFG["MAX_TRUCKS"]),
                    "ml_dispatch_mtu": float(simulation10.CFG["ML_DISPATCH_MTU"]),
                    "onway_radius": float(simulation10.CFG["ONWAY_RADIUS"]),
                    "truck_capacity": float(simulation10.CFG["TRUCK_CAPACITY"]),
                },
                "kpis": {
                    "total_bins": len(bins),
                    "urgent_bins": len(urgent),
                    "trucks_active": sum(1 for t in trucks if t["status"] != "idle"),
                    "collections_total": int(self.sim.total_collected),
                    "avg_fill": float(avg_fill),
                },
                "bins": bins,
                "trucks": trucks,
                "log": list(self.sim.log),
            }


def create_app() -> Flask:
    app = Flask(__name__)
    app.secret_key = os.environ.get("FLASK_SECRET_KEY", "dev-secret-change-me")
    # Make cookie/session behavior predictable on localhost.
    app.config.update(
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=False,
        SESSION_COOKIE_HTTPONLY=True,
    )

    manager = SimulationManager(sim=simulation10.Simulation(), lock=threading.Lock())

    def ensure_sim_started() -> None:
        manager.start()

    def authed() -> bool:
        return bool(session.get("admin_authed"))

    @app.get("/")
    def root():
        ensure_sim_started()
        return redirect(url_for("dashboard") if authed() else url_for("login"))

    @app.get("/login")
    def login():
        ensure_sim_started()
        if authed():
            return redirect(url_for("dashboard"))
        return render_template("login.html")

    @app.post("/login")
    def login_post():
        ensure_sim_started()
        email = (request.form.get("email") or "").strip()
        password = request.form.get("password") or ""
        print(f"Login attempt: email='{email}', password='{password}'")
        # Demo auth: accept any credentials
        session["admin_authed"] = True
        session["admin_email"] = email or "admin"
        print("Login successful, redirecting to dashboard")
        return redirect(url_for("dashboard"))

    @app.post("/logout")
    def logout():
        session.clear()
        return redirect(url_for("login"))

    @app.get("/dashboard")
    def dashboard():
        ensure_sim_started()
        print(f"Dashboard access, authed: {authed()}")
        if not authed():
            print("Not authed, redirect to login")
            return redirect(url_for("login"))
        print("Rendering dashboard")
        return render_template("dashboard.html")

    @app.get("/bins")
    def bins():
        ensure_sim_started()
        if not authed():
            return redirect(url_for("login"))
        return render_template("bins.html")

    @app.get("/trucks")
    def trucks():
        ensure_sim_started()
        if not authed():
            return redirect(url_for("login"))
        return render_template("trucks.html")

    @app.get("/routes")
    def routes():
        ensure_sim_started()
        if not authed():
            return redirect(url_for("login"))
        return render_template("routes.html")

    @app.get("/ml")
    def ml():
        ensure_sim_started()
        if not authed():
            return redirect(url_for("login"))
        return render_template("ml.html")

    @app.get("/analytics")
    def analytics():
        ensure_sim_started()
        if not authed():
            return redirect(url_for("login"))
        return render_template("analytics.html")

    @app.get("/alerts")
    def alerts():
        ensure_sim_started()
        if not authed():
            return redirect(url_for("login"))
        return render_template("alerts.html")

    @app.get("/settings")
    def settings():
        ensure_sim_started()
        if not authed():
            return redirect(url_for("login"))
        return render_template("settings.html")

    @app.get("/api/state")
    def api_state():
        ensure_sim_started()
        if not authed():
            return jsonify({"error": "unauthorized"}), 401
        return jsonify(manager.snapshot())

    @app.get("/api/sim-snapshot")
    def api_sim_snapshot():
        ensure_sim_started()
        if not authed():
            return jsonify({"error": "unauthorized"}), 401
        img_bytes = _render_simulation_image(manager.sim)
        return send_file(BytesIO(img_bytes), mimetype="image/png", max_age=0)

    @app.get("/api/me")
    def api_me():
        ensure_sim_started()
        if not authed():
            return jsonify({"authed": False})
        return jsonify({"authed": True, "email": session.get("admin_email", "admin")})

    return app


if __name__ == "__main__":
    app = create_app()
    app.run(host="127.0.0.1", port=5000, debug=True)

