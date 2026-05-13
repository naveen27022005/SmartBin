// Location type names for display
const LOCATION_TYPES = {
  0: "Market",
  1: "Residential",
  2: "Office",
  3: "Hospital",
  4: "Restaurant",
  5: "Bus Stand",
  6: "College",
  7: "Park"
};

// Waste type names for display
const WASTE_TYPES = {
  0: "Wet",
  1: "Dry",
  2: "Mixed"
};

// Category-based colors for bins
const CATEGORY_COLORS = {
  0: "#ff6b6b", // Market - Red
  1: "#4ecdc4", // Residential - Teal
  2: "#45b7d1", // Office - Blue
  3: "#f9ca24", // Hospital - Yellow
  4: "#f0932b", // Restaurant - Orange
  5: "#eb4d4b", // Bus Stand - Red-Orange
  6: "#6c5ce7", // College - Purple
  7: "#a29bfe"  // Park - Light Purple
};

function statusColor(status) {
  switch (status) {
    case "ml_urgent":
      return "#ff3a5c"; // red for ML urgent
    default:
      return "#27ae60"; // green for normal
  }
}

function getBinIcon(bin) {
  const baseColor = CATEGORY_COLORS[bin.location_type] || "#95a5a6";
  const statusColor = getStatusColor(bin.status);

  // Use urgent color if ML urgent, otherwise category color
  const finalColor = bin.status === "ml_urgent" ? statusColor : baseColor;

  const size = bin.status === "ml_urgent" ? 20 : 16;

  return L.divIcon({
    className: "bin-marker",
    html: `<div style="
      width:${size}px;
      height:${size}px;
      border-radius:50%;
      background:${finalColor};
      border:3px solid rgba(255,255,255,0.9);
      box-shadow:0 2px 8px rgba(0,0,0,0.3), 0 0 0 2px ${finalColor}40;
      display:flex;
      align-items:center;
      justify-content:center;
      font-size:10px;
      font-weight:bold;
      color:white;
      text-shadow:0 1px 2px rgba(0,0,0,0.5);
    ">${bin.fill_percent.toFixed(0)}%</div>`,
    iconSize: [size, size],
    iconAnchor: [size/2, size/2],
  });
}

function getStatusColor(status) {
  switch (status) {
    case "ml_urgent":
      return "#ff3a5c";
    default:
      return "#27ae60";
  }
}

function truckIcon(color = "#3498db") {
  return L.divIcon({
    className: "truck-marker",
    html: `<div style="
      width:32px;
      height:32px;
      border-radius:8px;
      background:${color};
      border:2px solid rgba(255,255,255,0.9);
      box-shadow:0 4px 12px rgba(0,0,0,0.4);
      display:flex;
      align-items:center;
      justify-content:center;
      font-size:16px;
    ">🚚</div>`,
    iconSize: [32, 32],
    iconAnchor: [16, 16],
  });
}

function createBinPopup(bin) {
  const locationName = LOCATION_TYPES[bin.location_type] || "Unknown";
  const wasteName = WASTE_TYPES[bin.waste_type] || "Unknown";
  const gasOhm = typeof bin.sensor?.gas_resistance_ohm === "number" ? `${bin.sensor.gas_resistance_ohm.toFixed(0)} Ω` : "—";
  const distanceMm = typeof bin.sensor?.distance_mm === "number" ? `${bin.sensor.distance_mm.toFixed(0)} mm` : "—";
  const statusText = bin.status === "ml_urgent" ? "🚨 URGENT" : "✅ NORMAL";

  return `
    <div style="font-family:Arial,sans-serif;max-width:250px;">
      <h4 style="margin:0 0 8px 0;color:#2c3e50;font-size:16px;">${bin.name}</h4>
      <div style="background:#f8f9fa;padding:8px;border-radius:4px;margin-bottom:8px;">
        <strong>${locationName}</strong> • ${wasteName} Waste
      </div>
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;font-size:13px;">
        <div><strong>Fill:</strong> ${bin.fill_percent.toFixed(1)}%</div>
        <div><strong>Load:</strong> ${bin.load_kg.toFixed(1)}kg</div>
        <div><strong>Decay:</strong> ${bin.decay_score.toFixed(2)}</div>
        <div><strong>Gas:</strong> ${gasOhm}</div>
        <div><strong>Distance:</strong> ${distanceMm}</div>
        <div><strong>Priority:</strong> ${bin.priority.toFixed(2)}</div>
      </div>
      ${bin.ml_predicted_mtu ? `<div style="margin-top:8px;"><strong>ML MTU:</strong> ${bin.ml_predicted_mtu.toFixed(1)} min</div>` : ''}
      <div style="margin-top:8px;padding:6px;background:${getStatusColor(bin.status)};color:white;border-radius:4px;text-align:center;font-weight:bold;">
        ${statusText}
      </div>
      ${bin.assigned_to ? `<div style="margin-top:4px;text-align:center;color:#e74c3c;"><strong>Assigned to Truck-${bin.assigned_to}</strong></div>` : ''}
    </div>
  `;
}

export function createSimMap(el, { center = [11.0168, 76.9558], zoom = 13, onBinClick } = {}) {
  const map = L.map(el, {
    zoomControl: true,
    scrollWheelZoom: true,
    doubleClickZoom: true,
    boxZoom: true,
    keyboard: true,
    dragging: true,
    touchZoom: true
  }).setView(center, zoom);

  // Enhanced tile layer with better visibility
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    minZoom: 10,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
    opacity: 0.8
  }).addTo(map);

  const binMarkers = new Map();
  const truckMarkers = new Map();

  // Add depot marker
  const depotIcon = L.divIcon({
    className: "depot-marker",
    html: `<div style="
      width:40px;
      height:40px;
      border-radius:50%;
      background:#ffd700;
      border:4px solid #ffffff;
      box-shadow:0 4px 16px rgba(0,0,0,0.4);
      display:flex;
      align-items:center;
      justify-content:center;
      font-size:18px;
      font-weight:bold;
      color:#2c3e50;
    ">🏭</div>`,
    iconSize: [40, 40],
    iconAnchor: [20, 20],
  });

  const depotLatLng = [11.0168 + (10.5 - 6) * 0.0035, 76.9558 + (0.5 - 6) * 0.0035];
  L.marker(depotLatLng, { icon: depotIcon })
    .addTo(map)
    .bindPopup(`
      <div style="text-align:center;font-family:Arial,sans-serif;">
        <h4 style="margin:0;color:#2c3e50;">🚛 DEPOT</h4>
        <p style="margin:5px 0;color:#7f8c8d;">Truck Dispatch Center</p>
      </div>
    `);

  function animateMarker(marker, targetLatLng, duration = 800) {
    const startLatLng = marker.getLatLng();
    const startTime = Date.now();

    function animate() {
      const elapsed = Date.now() - startTime;
      const progress = Math.min(elapsed / duration, 1);

      // Easing function for smoother animation
      const easeInOut = progress < 0.5
        ? 2 * progress * progress
        : 1 - Math.pow(-2 * progress + 2, 2) / 2;

      const lat = startLatLng.lat + (targetLatLng.lat - startLatLng.lat) * easeInOut;
      const lng = startLatLng.lng + (targetLatLng.lng - startLatLng.lng) * easeInOut;

      marker.setLatLng([lat, lng]);

      if (progress < 1) {
        requestAnimationFrame(animate);
      }
    }

    animate();
  }

  function upsertBins(bins) {
    // Clear existing markers not in current bins
    const currentIds = new Set(bins.map(b => String(b.id)));
    for (const [id, marker] of binMarkers) {
      if (!currentIds.has(id)) {
        map.removeLayer(marker);
        binMarkers.delete(id);
      }
    }

    for (const b of bins) {
      const key = String(b.id);
      // Enhanced coordinate mapping for better distribution
      const lat = 11.0168 + (b.y - 6) * 0.0035;
      const lng = 76.9558 + (b.x - 6) * 0.0035;
      const pos = [lat, lng];
      const icon = getBinIcon(b);

      if (!binMarkers.has(key)) {
        const m = L.marker(pos, { icon }).addTo(map);
        m.bindPopup(createBinPopup(b));
        m.on("click", () => onBinClick?.(b.id));
        binMarkers.set(key, m);
      } else {
        const m = binMarkers.get(key);
        m.setLatLng(pos);
        m.setIcon(icon);
        m.setPopupContent(createBinPopup(b));
      }
    }
  }

  function upsertTrucks(trucks) {
    // Clear existing markers not in current trucks
    const currentIds = new Set(trucks.map(t => String(t.id)));
    for (const [id, marker] of truckMarkers) {
      if (!currentIds.has(id)) {
        map.removeLayer(marker);
        truckMarkers.delete(id);
      }
    }

    for (const t of trucks) {
      const key = String(t.id);
      const lat = 11.0168 + (t.y - 6) * 0.0035;
      const lng = 76.9558 + (t.x - 6) * 0.0035;
      const pos = [lat, lng];

      const truckPopup = `
        <div style="font-family:Arial,sans-serif;max-width:200px;">
          <h4 style="margin:0 0 8px 0;color:#2c3e50;">🚛 ${t.name}</h4>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:4px;font-size:13px;">
            <div><strong>Load:</strong></div>
            <div>${t.load_kg.toFixed(1)}/${t.capacity_kg.toFixed(1)}kg</div>
            <div><strong>Status:</strong></div>
            <div>${t.status}</div>
            ${t.target ? `<div><strong>Target:</strong></div><div>Bin-${t.target}</div>` : ''}
          </div>
          ${t.partial_note ? `<div style="margin-top:8px;color:#e74c3c;"><em>${t.partial_note}</em></div>` : ''}
        </div>
      `;

      if (!truckMarkers.has(key)) {
        const m = L.marker(pos, { icon: truckIcon(t.color) }).addTo(map);
        m.bindPopup(truckPopup);
        truckMarkers.set(key, m);
      } else {
        const marker = truckMarkers.get(key);
        animateMarker(marker, L.latLng(pos), 800);
        marker.setPopupContent(truckPopup);
      }
    }
  }

  // Add legend
  const legend = L.control({ position: 'bottomright' });

  legend.onAdd = function(map) {
    const div = L.DomUtil.create('div', 'info legend');
    div.style.background = 'rgba(10,18,34,0.92)';
    div.style.padding = '14px';
    div.style.borderRadius = '10px';
    div.style.boxShadow = '0 4px 16px rgba(0,0,0,0.35)';
    div.style.fontFamily = 'Arial, sans-serif';
    div.style.fontSize = '12px';
    div.style.maxWidth = '220px';
    div.style.color = '#f5f7fb';

    div.innerHTML = `
      <h4 style="margin:0 0 8px 0;color:#f5f7fb;font-size:14px;">📍 Bin Categories</h4>
      <div style="display:grid;grid-template-columns:auto 1fr;gap:6px 10px;align-items:center;">
        ${Object.entries(LOCATION_TYPES).map(([id, name]) => `
          <div style="width:14px;height:14px;border-radius:50%;background:${CATEGORY_COLORS[id]};border:1px solid rgba(255,255,255,0.8);box-shadow:0 0 0 1px rgba(0,0,0,0.1);"></div>
          <div style="color:#f5f7fb;">${name}</div>
        `).join('')}
      </div>
      <hr style="margin:10px 0;border:none;border-top:1px solid rgba(255,255,255,0.12);">
      <h4 style="margin:8px 0 6px 0;color:#f5f7fb;font-size:14px;">🚨 Status</h4>
      <div style="display:grid;grid-template-columns:auto 1fr;gap:6px 10px;align-items:center;">
        <div style="width:14px;height:14px;border-radius:50%;background:#e74c3c;border:1px solid rgba(255,255,255,0.8);"></div>
        <div style="color:#f5f7fb;">Urgent</div>
        <div style="width:14px;height:14px;border-radius:50%;background:#9b59b6;border:1px solid rgba(255,255,255,0.8);"></div>
        <div style="color:#f5f7fb;">ML Urgent</div>
        <div style="width:14px;height:14px;border-radius:50%;background:#f39c12;border:1px solid rgba(255,255,255,0.8);"></div>
        <div style="color:#f5f7fb;">Warning</div>
        <div style="width:14px;height:14px;border-radius:50%;background:#27ae60;border:1px solid rgba(255,255,255,0.8);"></div>
        <div style="color:#f5f7fb;">Normal</div>
      </div>
    `;

    return div;
  };

  legend.addTo(map);

  return { map, upsertBins, upsertTrucks };
}