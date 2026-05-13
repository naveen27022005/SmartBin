"""
============================================================
  SMART WASTE OPTIMIZATION AND COLLECTION SYSTEM
  Full Animated Simulation - Python (Matplotlib)

  CHANGES IN THIS VERSION:
  1. Bins REFILL after collection (simulate continuous waste)
  2. Partial collection — truck takes only what fits, rest stays in bin
  3. 20 bins on the map
  4. Truck dispatches as soon as >= 2 bins are urgent
  5. On return to depot, truck collects bins it passes near (on-the-way)

  CONTROLS:
  [SPACE]  Pause / Resume
  [+/-]    Speed up / Slow down
  [F]      Force a random bin to fill up NOW
  [R]      Reset simulation
  [Q]      Quit
============================================================
"""

import math, random, time, collections
from datetime import datetime, timedelta
import joblib
import os
import pandas as pd
import numpy as np
import json
from dataclasses import dataclass
from typing import Any, Dict, Optional
from urllib.request import urlopen, Request
from urllib.error import URLError, HTTPError

# Matplotlib is only required for the animated desktop visualizer.
# For the Flask dashboard backend we skip importing it to avoid heavy GUI/PIL deps.
USE_MPL = (__name__ == "__main__") or (os.environ.get("SW_ENABLE_MPL", "0") == "1")
if USE_MPL:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import matplotlib.patches as mpatches
    import matplotlib.animation as animation
    from matplotlib.patches import Circle
    from matplotlib.gridspec import GridSpec

    matplotlib.rcParams['toolbar'] = 'None'
else:
    matplotlib = None
    plt = None
    mpatches = None
    animation = None
    Circle = None
    GridSpec = None

# ============================================================
#  CONFIGURATION
# ============================================================
CFG = dict(
    FILL_URGENT       = 80.0,
    FILL_WARN         = 60.0,
    LOAD_URGENT       = 15.0,
    DECAY_URGENT      = 0.60,
    MAX_BIN_LOAD      = 20.0,
    TRUCK_CAPACITY    = 80.0,
    TRUCK_SPEED       = 1.8,
    DISPATCH_INTERVAL = 20.0,      # periodic check interval (seconds)
    DISPATCH_THRESHOLD= 2,         # dispatch truck when >= this many bins urgent
    FILL_RATE_MIN     = 0.18,
    FILL_RATE_MAX     = 0.85,
    COLLECT_TIME      = 2.0,
    REFILL_START_FILL = 5.0,       # fill level after collection resets to this
    REFILL_START_LOAD = 1.0,       # load after collection resets to this
    REFILL_START_DECAY= 0.05,      # decay after collection resets to this
    ONWAY_RADIUS      = 1.2,       # how close (units) a bin must be to truck's return path
    W_FILL  = 0.4,
    W_LOAD  = 0.3,
    W_DECAY = 0.3,
    SIM_SPEED         = 1.5,
    MAX_TRUCKS        = 4,
    NUM_BINS          = 20,
    ML_PREDICT_INTERVAL = 15.0,   # every 15 sim-seconds run ML prediction
    ML_DISPATCH_MTU     = 30.0,   # dispatch truck if ML predicts < 30 mins
    HISTORY_READINGS    = 3,      # need 3 readings before ML activates
)

TRUCK_COLORS = ['#00d4ff', '#ff6ec7', '#a8ff78', '#ffbe0b']

DEPOT = dict(x=0.5, y=10.5, name='DEPOT')

# Location type encoding (matches training data)
# 0=Market, 1=Residential, 2=Office, 3=Hospital, 4=Restaurant, 5=Bus Stand, 6=College, 7=Park
# Waste type encoding: 0=Wet, 1=Dry, 2=Mixed

# 20 bins organized by location type with realistic Coimbatore positioning
BIN_DEFS = [
    # MARKET AREA (0) - Central business district
    dict(id=1,  name='B-01', x=5.5,  y=9.5,  fill=15, load=3.0,  decay=0.10, location_type=0, waste_type=0),  # Gandhi Market
    dict(id=2,  name='B-02', x=6.5,  y=9.8,  fill=20, load=4.0,  decay=0.12, location_type=0, waste_type=0),  # Flower Market
    dict(id=17, name='B-17', x=5.8,  y=8.8,  fill=25, load=5.0,  decay=0.15, location_type=0, waste_type=0),  # Vegetable Market

    # RESIDENTIAL AREAS (1) - Neighborhoods
    dict(id=3,  name='B-03', x=2.5,  y=8.5,  fill=25, load=5.0,  decay=0.15, location_type=1, waste_type=2),  # RS Puram
    dict(id=4,  name='B-04', x=3.2,  y=7.8,  fill=10, load=2.0,  decay=0.08, location_type=1, waste_type=2),  # Gandhipuram
    dict(id=15, name='B-15', x=1.8,  y=6.5,  fill=25, load=5.0,  decay=0.14, location_type=1, waste_type=2),  # Saibaba Colony
    dict(id=16, name='B-16', x=4.0,  y=5.5,  fill=40, load=8.0,  decay=0.30, location_type=1, waste_type=0),  # Peelamedu

    # OFFICE COMPLEXES (2) - Business districts
    dict(id=8,  name='B-08', x=8.5,  y=8.5,  fill=45, load=9.0,  decay=0.35, location_type=2, waste_type=1),  # Brookefields Mall
    dict(id=9,  name='B-09', x=9.2,  y=7.8,  fill=20, load=4.0,  decay=0.10, location_type=2, waste_type=1),  # Fun Republic Mall
    dict(id=20, name='B-20', x=7.8,  y=6.5,  fill=30, load=6.0,  decay=0.20, location_type=2, waste_type=1),  # IT Park

    # HOSPITALS (3) - Medical facilities
    dict(id=10, name='B-10', x=10.5, y=9.0,  fill=35, load=7.0,  decay=0.22, location_type=3, waste_type=2),  # PSG Hospitals

    # RESTAURANTS (4) - Food service areas
    dict(id=6,  name='B-06', x=6.8,  y=7.2,  fill=55, load=11.0, decay=0.40, location_type=4, waste_type=0),  # Race Course Restaurant
    dict(id=7,  name='B-07', x=7.5,  y=6.8,  fill=30, load=6.0,  decay=0.20, location_type=4, waste_type=0),  # Food Court
    dict(id=19, name='B-19', x=9.5,  y=5.8,  fill=20, load=4.0,  decay=0.12, location_type=4, waste_type=0),  # Hotel Saravana Bhavan

    # BUS STANDS (5) - Transportation hubs
    dict(id=5,  name='B-05', x=8.0,  y=10.2, fill=30, load=6.0,  decay=0.18, location_type=5, waste_type=2),  # Central Bus Stand
    dict(id=18, name='B-18', x=9.8,  y=4.2,  fill=50, load=10.0, decay=0.38, location_type=5, waste_type=2),  # Omni Bus Stand

    # COLLEGES (6) - Educational institutions
    dict(id=11, name='B-11', x=3.5,  y=4.5,  fill=70, load=14.0, decay=0.55, location_type=6, waste_type=1),  # PSG College
    dict(id=12, name='B-12', x=4.2,  y=3.8,  fill=15, load=3.0,  decay=0.08, location_type=6, waste_type=2),  # CIT Campus

    # PARKS (7) - Recreational areas
    dict(id=13, name='B-13', x=2.0,  y=3.0,  fill=60, load=12.0, decay=0.45, location_type=7, waste_type=1),  # VOC Park
    dict(id=14, name='B-14', x=1.5,  y=2.5,  fill=35, load=7.0,  decay=0.22, location_type=7, waste_type=1),  # Sim's Park
]

# ============================================================
#  BIN CLASS — with ML history tracking
# ============================================================
def get_time_slot(hour):
    if   0  <= hour <  6:  return 0   # night
    elif 6  <= hour < 10:  return 1   # morning
    elif 10 <= hour < 14:  return 2   # afternoon
    elif 14 <= hour < 19:  return 3   # evening
    else:                   return 4   # late_night

class Bin:
    def __init__(self, d):
        self.id            = d['id']
        self.name          = d['name']
        self.x             = d['x']
        self.y             = d['y']
        self.fill          = float(d['fill'])
        self.load          = float(d['load'])
        self.decay         = float(d['decay'])
        self.fill_rate     = random.uniform(CFG['FILL_RATE_MIN'], CFG['FILL_RATE_MAX'])
        self.assigned_to   = None
        self.pulse         = random.uniform(0, math.pi * 2)
        self.times_collected       = 0
        self.times_collected_today = 0

        # ML integration fields
        self.location_type  = d.get('location_type', 1)
        self.waste_type     = d.get('waste_type', 2)

        # Rolling history buffer — stores last 3 readings (fill, load, decay)
        # Each reading is (fill, load, decay) tuple
        self.history        = collections.deque(maxlen=3)

        # ML state
        self.ml_predicted_mtu   = None   # minutes_to_urgent from model
        self.ml_active          = False  # True once 3 readings available
        self.ml_urgent          = False  # True if ML predicts urgent soon
        self.last_history_time  = 0.0   # sim time of last history save
        self.hours_since_collection = 0.0

        # External sensor integration (Bin-01 can be driven from ThingSpeak)
        self.external_mode = False
        self.last_external_reading_ts = None  # ISO string from ThingSpeak, if available
        self.sensor_distance_mm = None        # distance in mm
        self.sensor_gas_ohm = None            # gas resistance in ohm
        self.sensor_temp_c = None             # temperature in Celsius
        self.sensor_humidity_pct = None       # humidity percentage
        self.sensor_load_g = None             # raw load in grams (optional for UI)

        # Initialize history with starting values
        for _ in range(3):
            self.history.append((self.fill, self.load, self.decay))

    def is_threshold_crossed(self):
        """Hard threshold check — only used internally for partial collect safety"""
        return (self.fill  >= CFG['FILL_URGENT']  or
                self.load  >= CFG['LOAD_URGENT']  or
                self.decay >= CFG['DECAY_URGENT'])

    def is_urgent(self):
        """
        PRIMARY urgency check used by ALL dispatch/routing logic.
        - Only ML model output should determine urgent state.
        - If ML is not yet active or has no prediction, return False.
        """
        if not self.ml_active:
            return False
        return bool(self.ml_urgent)

    def is_urgent_ml(self):
        """Alias kept for compatibility — same as is_urgent()"""
        return self.is_urgent()

    def save_history(self, sim_time):
        """Save current reading to history buffer every 15 sim-seconds"""
        if sim_time - self.last_history_time >= CFG['ML_PREDICT_INTERVAL']:
            self.history.append((self.fill, self.load, self.decay))
            self.last_history_time = sim_time
            self.ml_active = len(self.history) >= CFG['HISTORY_READINGS']

    def build_feature_vector(self, real_now):
        """
        Build the 19-feature vector for ML model prediction.
        Uses real datetime for hour/day/weekend features.
        """
        h      = list(self.history)
        curr   = h[-1]
        prev1  = h[-2] if len(h) >= 2 else h[-1]
        prev2  = h[-3] if len(h) >= 3 else h[-2] if len(h) >= 2 else h[-1]

        # Rates per minute (15 min interval)
        fr = max(0.0, (curr[0] - prev1[0]) / CFG['ML_PREDICT_INTERVAL'])
        lr = max(0.0, (curr[1] - prev1[1]) / CFG['ML_PREDICT_INTERVAL'])
        dr = max(0.0, (curr[2] - prev1[2]) / CFG['ML_PREDICT_INTERVAL'])

        fv = {
            'fill_percent'           : curr[0],
            'load_kg'                : curr[1],
            'decay_score'            : curr[2],
            'fill_15min_ago'         : prev1[0],
            'fill_30min_ago'         : prev2[0],
            'load_15min_ago'         : prev1[1],
            'decay_15min_ago'        : prev1[2],
            'fill_rate_per_min'      : fr,
            'load_rate_per_min'      : lr,
            'decay_rate_per_min'     : dr,
            'hour_of_day'            : real_now.hour,
            'day_of_week'            : real_now.weekday(),
            'is_weekend'             : 1 if real_now.weekday() >= 5 else 0,
            'time_slot'              : get_time_slot(real_now.hour),
            'bin_id_encoded'         : self.id - 1,
            'location_type'          : self.location_type,
            'waste_type'             : self.waste_type,
            'hours_since_collection' : self.hours_since_collection,
            'times_collected_today'  : self.times_collected_today,
        }
        # Extra sensor features (used if your model expects them)
        if self.sensor_distance_mm is not None:
            fv['distance_mm'] = float(self.sensor_distance_mm)
        if self.sensor_gas_ohm is not None:
            fv['gas_resistance_ohm'] = float(self.sensor_gas_ohm)
            fv['gas_ohm'] = float(self.sensor_gas_ohm)  # alias for alternate training names
        if self.sensor_temp_c is not None:
            fv['temperature_c'] = float(self.sensor_temp_c)
            fv['temp_c'] = float(self.sensor_temp_c)
        if self.sensor_humidity_pct is not None:
            fv['humidity_pct'] = float(self.sensor_humidity_pct)
            fv['humidity'] = float(self.sensor_humidity_pct)
        return fv

    def apply_external_sensor_reading(
        self,
        *,
        ts_iso: Optional[str],
        distance_mm: Optional[float],
        gas_ohm: Optional[float],
        temp_c: Optional[float],
        humidity_pct: Optional[float],
        load_g: Optional[float],
        bin_depth_mm: Optional[float],
        decay_ohm_min: Optional[float],
        decay_ohm_max: Optional[float],
    ) -> None:
        """
        Update this bin's live values from external hardware.

        Notes:
        - Simulation uses fill% (0..100), load_kg, decay_score (0..1).
        - Your model may instead consume distance_mm/gas_resistance_ohm/temp_c/humidity_pct.
          We store those raw sensor values too, and the ML layer can adapt to the model schema.
        """
        self.external_mode = True
        self.last_external_reading_ts = ts_iso
        self.sensor_distance_mm = distance_mm
        self.sensor_gas_ohm = gas_ohm
        self.sensor_temp_c = temp_c
        self.sensor_humidity_pct = humidity_pct
        self.sensor_load_g = load_g

        # Derive simulation-friendly fields (best-effort, configurable)
        if load_g is not None:
            self.load = max(0.0, float(load_g) / 1000.0)  # grams -> kg

        if distance_mm is not None and bin_depth_mm and bin_depth_mm > 0:
            # Interpret distance as "empty headspace" (ultrasonic): smaller distance => more filled
            fill_pct = (1.0 - (float(distance_mm) / float(bin_depth_mm))) * 100.0
            self.fill = max(0.0, min(100.0, fill_pct))
            print(f"[BIN-01] Updated fill from sensor: distance={distance_mm}mm, depth={bin_depth_mm}mm, fill={self.fill:.1f}%, load={self.load:.2f}kg")

        # decay_score is not the same as gas resistance; normalize if bounds are provided
        # Higher gas resistance should map to higher decay score.
        # Example: with min=1000 and max=1000000, gas_ohm=190100 -> decay ~0.19.
        if gas_ohm is not None and decay_ohm_min is not None and decay_ohm_max is not None and decay_ohm_max != decay_ohm_min:
            x = (float(gas_ohm) - float(decay_ohm_min)) / (float(decay_ohm_max) - float(decay_ohm_min))
            self.decay = max(0.0, min(1.0, x))
            print(f"[BIN-01] Updated decay from sensor: gas_ohm={gas_ohm}, decay={self.decay:.2f}")

        # Keep history in sync so ML can run immediately for external bins
        self.history.append((self.fill, self.load, self.decay))
        self.ml_active = len(self.history) >= CFG['HISTORY_READINGS']


    def priority(self):
        """
        Priority for route ordering.
        Rules (highest to lowest):
          10.0 → fill >= 98% (overflowing, collect immediately)
           5.0 → fill >= 90% OR (ML MTU<=5 AND fill>=70%)
           2.0 → fill >= 80% OR (ML MTU<=15 AND fill>=60%)
          base → normal weighted score
        Bins below 60% fill NEVER get elevated priority from ML —
        prevents sending trucks to low-fill fast-filling bins while
        high-fill bins wait.
        """
        # Absolute overflow — always first
        if self.fill >= 98.0:
            return 10.0

        # High fill + ML critical
        if self.fill >= 90.0:
            return 5.0
        if self.ml_active and self.ml_predicted_mtu is not None:
            if self.ml_predicted_mtu <= 5 and self.fill >= 70.0:
                return 5.0

        # Threshold zone + ML high
        if self.fill >= 80.0:
            return 2.0
        if self.ml_active and self.ml_predicted_mtu is not None:
            if self.ml_predicted_mtu <= 15 and self.fill >= 60.0:
                return 2.0

        # Normal weighted score — fill below 60% stays here regardless of MTU
        fn = self.fill  / 100.0
        ln = self.load  / CFG['MAX_BIN_LOAD']
        dn = self.decay
        base = CFG['W_FILL']*fn + CFG['W_LOAD']*ln + CFG['W_DECAY']*dn
        # Small ML boost only for bins already in warning zone
        if (self.ml_active and self.ml_predicted_mtu is not None
                and self.fill >= CFG['FILL_WARN']
                and self.ml_predicted_mtu < 30):
            base = min(1.5, base * 1.4)
        return base

    def update(self, dt):
        self.fill  = min(100.0, self.fill  + self.fill_rate * dt)
        self.load  = min(CFG['MAX_BIN_LOAD'], self.load + self.fill_rate * 0.18 * dt)
        self.decay = min(1.0, self.decay + self.fill_rate * 0.008 * dt)
        self.pulse += dt * 2.5
        self.hours_since_collection += dt / 3600.0

    def color(self):
        """Single color system — no mixing of red and pink"""
        if self.ml_active:
            # ML is driving — use only ML-based colors
            if self.ml_urgent:               return '#ff00ff'   # magenta — ML urgent
            if self.fill >= CFG['FILL_WARN']: return '#ff9500'  # orange — warning
            return '#00cc66'                                     # green — normal
        else:
            # ML not active yet — use threshold colors
            if self.is_threshold_crossed():  return '#ff3a5c'   # red — threshold
            if self.fill >= CFG['FILL_WARN']: return '#ff9500'  # orange
            return '#00cc66'                                     # green

    def reset_after_collection(self):
        self.fill  = CFG['REFILL_START_FILL']
        self.load  = CFG['REFILL_START_LOAD']
        self.decay = CFG['REFILL_START_DECAY']
        self.assigned_to             = None
        self.times_collected        += 1
        self.times_collected_today  += 1
        self.hours_since_collection  = 0.0
        self.ml_predicted_mtu        = None
        self.ml_urgent               = False
        self.fill_rate = random.uniform(CFG['FILL_RATE_MIN'], CFG['FILL_RATE_MAX'])
        # Reset history to new low values
        for _ in range(3):
            self.history.append((self.fill, self.load, self.decay))


@dataclass(frozen=True)
class ThingSpeakConfig:
    channel_id: str
    read_api_key: Optional[str]
    # field numbers (1-8) for each signal
    distance_field: int = 1
    distance_scale_to_mm: float = 10.0  # 10.0 if channel stores cm, 1.0 if already mm
    temp_c_field: int = 2
    humidity_field: int = 3
    gas_ohm_field: int = 4
    load_g_field: Optional[int] = 5
    gas_scale_to_ohm: float = 1.0  # e.g. 1000.0 if channel stores kΩ
    poll_seconds: float = 2.0
    timeout_seconds: float = 2.0


def load_thingspeak_config() -> Optional[ThingSpeakConfig]:
    """
    ThingSpeak configuration with hardcoded credentials.
    Channel ID: 3358228
    Distance field: already in mm (scale 1.0)
    """
    return ThingSpeakConfig(
        channel_id="3358228",
        read_api_key="H8IMOEZQ95ZTNA7M",
        distance_field=1,
        distance_scale_to_mm=1.0,  # Distance is already in mm
        temp_c_field=2,
        humidity_field=3,
        gas_ohm_field=4,
        load_g_field=5,
        gas_scale_to_ohm=1000.0,  # ThingSpeak gas field is in kilo-ohms
        poll_seconds=2.0,
        timeout_seconds=2.0,
    )


def fetch_thingspeak_last(cfg: ThingSpeakConfig) -> Optional[Dict[str, Any]]:
    """
    Fetch the latest feed row from ThingSpeak channel.
    Returns a dict with parsed sensor values (best-effort).
    """
    url = f"https://api.thingspeak.com/channels/{cfg.channel_id}/feeds/last.json"
    if cfg.read_api_key:
        url += f"?api_key={cfg.read_api_key}"
    req = Request(url, headers={"Accept": "application/json", "User-Agent": "smart-waste-dashboard/1.0"})
    try:
        with urlopen(req, timeout=cfg.timeout_seconds) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
        data = json.loads(raw)
        print(f"[ThingSpeak] Fetched data: {data}")
    except (URLError, HTTPError, TimeoutError, ValueError) as e:
        print(f"[ThingSpeak] Fetch error: {e}")
        return None

    def _get_field(n: Optional[int]) -> Optional[float]:
        if not n:
            return None
        v = data.get(f"field{int(n)}")
        if v is None:
            return None
        s = str(v).strip()
        if s == "":
            return None
        try:
            return float(s)
        except Exception:
            return None

    distance_cm = _get_field(cfg.distance_field)
    gas_raw = _get_field(cfg.gas_ohm_field)
    gas_ohm = (float(gas_raw) * float(cfg.gas_scale_to_ohm)) if gas_raw is not None else None
    result = {
        "created_at": data.get("created_at"),
        "distance_mm": (distance_cm * float(cfg.distance_scale_to_mm)) if distance_cm is not None else None,
        "gas_ohm": gas_ohm,
        "temp_c": _get_field(cfg.temp_c_field),
        "humidity_pct": _get_field(cfg.humidity_field),
        "load_g": _get_field(cfg.load_g_field),
    }
    print(f"[ThingSpeak] Parsed result: {result}")
    return result


# ============================================================
#  TRUCK CLASS
# ============================================================
class Truck:
    def __init__(self, tid):
        self.id            = tid
        self.name          = f'Truck-{tid}'
        self.color         = TRUCK_COLORS[(tid-1) % len(TRUCK_COLORS)]
        self.x             = DEPOT['x']
        self.y             = DEPOT['y']
        self.load          = 0.0
        self.status        = 'idle'   # idle|moving|collecting|returning
        self.route         = []       # list of bin ids
        self.target        = None
        self.collect_timer = 0.0
        self.trail         = collections.deque(maxlen=50)
        self.total_dist    = 0.0
        self.partial_note  = ''       # for showing partial collection info

    def remaining_cap(self):
        return CFG['TRUCK_CAPACITY'] - self.load

    def is_available(self):
        return self.status not in ('returning',) and self.remaining_cap() > 1.0


# ============================================================
#  SIMULATION ENGINE
# ============================================================
class Simulation:
    def __init__(self):
        self.bins            = [Bin(d) for d in BIN_DEFS]
        self.trucks          = []
        self.sim_time        = 0.0
        self.last_dispatch   = -999.0
        self.total_collected = 0
        self.paused          = False
        self.log             = collections.deque(maxlen=16)
        self.speed           = CFG['SIM_SPEED']
        self.reroute_flash   = 0.0

        # ML integration
        self.ml_model        = None   # loaded model
        self.ml_enabled      = False  # True if model loaded successfully
        self.ml_predictions  = {}     # bin_id → predicted MTU
        self.last_ml_run     = 0.0    # sim time of last ML prediction run
        self.real_start_time = datetime.now()  # real clock when sim started
        self._load_ml_model()
        self.add_log('System online. Monitoring 20 bins.', 'info')
        self.add_log(f'ML enabled: {"Yes" if self.ml_enabled else "No"}', 'info')
        # External source for Bin-01 (optional)
        self._thingspeak_cfg = load_thingspeak_config()
        self._last_thingspeak_poll_real = 0.0

    def _load_ml_model(self):
        """Load the trained ML model if available"""
        # Default: look for the model in the project root.
        # You can override with environment variable SW_MODEL_PATH.
        model_path = os.environ.get("SW_MODEL_PATH", "waste_urgency_model_new.pkl")
        if not os.path.isabs(model_path):
            model_path = os.path.join(os.path.dirname(__file__), model_path)

        if os.path.exists(model_path):
            try:
                self.ml_model   = joblib.load(model_path)
                self.ml_enabled = True
                print(f"  ML Model loaded: {model_path}")
            except Exception as e:
                print(f"  ML Model load failed: {e} — using rule-based only")
                self.ml_enabled = False
        else:
            print(f"  ML Model not found at: {model_path} - using rule-based urgency only")
            self.ml_enabled = False

        # If ML model isn't enabled, force bins into rule-based mode
        if not self.ml_enabled:
            for b in self.bins:
                b.ml_active = False
                b.ml_urgent = False
                b.ml_predicted_mtu = None

    def get_real_time(self):
        """
        Get current real datetime for ML features.
        Sim time is accelerated but real clock gives hour/day patterns.
        """
        return datetime.now()

    def run_ml_predictions(self):
        """
        Run ML model on all bins every ML_PREDICT_INTERVAL sim-seconds.
        Updates each bin's ml_predicted_mtu and ml_urgent flag.
        """
        if not self.ml_enabled: return
        real_now = self.get_real_time()

        default_feature_cols = [
            'fill_percent', 'load_kg', 'decay_score',
            'fill_15min_ago', 'fill_30min_ago',
            'load_15min_ago', 'decay_15min_ago',
            'fill_rate_per_min', 'load_rate_per_min', 'decay_rate_per_min',
            'hour_of_day', 'day_of_week', 'is_weekend', 'time_slot',
            'bin_id_encoded', 'location_type', 'waste_type',
            'hours_since_collection', 'times_collected_today',
        ]
        # If the model exposes expected feature names (sklearn), adapt automatically.
        feature_names = getattr(self.ml_model, "feature_names_in_", None)
        feature_cols = list(feature_names) if feature_names is not None and len(feature_names) else default_feature_cols

        rows = []
        active_bins = []

        for b in self.bins:
            b.save_history(self.sim_time)
            if not b.ml_active: continue
            fv = b.build_feature_vector(real_now)
            rows.append([fv.get(c, 0.0) for c in feature_cols])
            active_bins.append(b)

        if not rows: return

        try:
            df      = pd.DataFrame(rows, columns=feature_cols)
            preds   = self.ml_model.predict(df)

            for b, mtu in zip(active_bins, preds):
                mtu = max(0.0, float(mtu))
                b.ml_predicted_mtu = round(mtu, 1)
                # ML urgent rules:
                # 1. Threshold already crossed → always urgent
                # 2. ML predicts soon AND fill is above warning level (>=60%)
                #    → proactive dispatch makes sense (bin is already filling up)
                # 3. Fill below 60% → never dispatch proactively even if MTU is low
                #    (model may over-predict rate for fast-filling locations)
                threshold_crossed = b.is_threshold_crossed()
                ml_predicts_soon  = (mtu <= CFG['ML_DISPATCH_MTU']
                                     and b.fill >= CFG['FILL_WARN'])
                b.ml_urgent = threshold_crossed or ml_predicts_soon
                self.ml_predictions[b.id] = mtu

        except Exception as e:
            print(f"  ML prediction failed: {e}")
            self.add_log(f"ML prediction failed: {e}", "warn")

    def add_log(self, msg, kind='info'):
        t = int(self.sim_time)
        self.log.appendleft(f"[T+{t:>4}] {msg}")

    @staticmethod
    def dist(ax, ay, bx, by):
        return math.sqrt((bx - ax)**2 + (by - ay)**2)

    def get_bin(self, bid):
        for b in self.bins:
            if b.id == bid: return b
        return None

    # ── Greedy priority-aware route ────────────────────────
    def greedy_route(self, sx, sy, candidate_bins, cap):
        """
        Priority-aware greedy routing.
        CRITICAL bins (priority >= 5.0 = fill>=98% or MTU<=0) are
        pulled to the FRONT of the route regardless of distance.
        Remaining bins use distance/priority cost as before.
        """
        remaining = list(candidate_bins)

        # ── Step 1: Pull critical bins to front first ──────
        critical = [b for b in remaining if b.priority() >= 5.0]
        normal   = [b for b in remaining if b.priority() <  5.0]

        route, cx, cy, used = [], sx, sy, 0.0

        # Sort critical bins by distance from start (closest first)
        critical.sort(key=lambda b: self.dist(cx, cy, b.x, b.y))
        for b in critical:
            collectible = min(b.load, cap - used)
            if collectible <= 0: continue
            route.append(b.id)
            used += collectible
            cx, cy = b.x, b.y

        # ── Step 2: Normal greedy for remaining bins ───────
        remaining = normal
        while remaining:
            best, best_cost = None, 1e9
            for b in remaining:
                collectible = min(b.load, cap - used)
                if collectible <= 0: continue
                d = self.dist(cx, cy, b.x, b.y)
                p = b.priority()
                c = d / p if p > 0 else 1e9
                if c < best_cost:
                    best_cost = c; best = b
            if best is None: break
            route.append(best.id)
            used += min(best.load, cap - used)
            cx, cy = best.x, best.y
            remaining.remove(best)

        return route

    # ── Partial collection (Change 2) ─────────────────────
    def collect_bin(self, truck, b):
        """
        Change 2: Truck takes only what fits. Rest stays in bin.
        Bin resets to remainder after partial or full collection.
        """
        cap_left     = truck.remaining_cap()
        waste_in_bin = b.load   # current load in bin

        if waste_in_bin <= cap_left:
            # Full collection
            collected_load  = waste_in_bin
            truck.partial_note = ''
            b.reset_after_collection()
            msg = f'{truck.name} FULL collect {b.name} [{truck.load + collected_load:.1f}kg]'
        else:
            # Partial collection — take only what fits
            fraction        = cap_left / waste_in_bin
            collected_load  = cap_left
            remaining_fill  = b.fill * (1 - fraction)
            remaining_load  = waste_in_bin - cap_left

            b.fill  = remaining_fill
            b.load  = remaining_load
            b.decay = b.decay * (1 - fraction)
            # CRITICAL FIX: Don't clear assignment if bin still has waste above threshold
            # Only clear urgent flags if bin fills drop below threshold
            if b.fill < CFG['FILL_WARN'] and b.load < CFG['LOAD_URGENT']:
                b.assigned_to = None
                b.ml_urgent = False
                b.ml_predicted_mtu = None
            # else: bin still urgent → keep assigned so it can be collected again
            truck.partial_note = f'partial ({fraction*100:.0f}%)'
            msg = (f'{truck.name} PARTIAL {b.name}: took {collected_load:.1f}kg, '
                   f'{remaining_load:.1f}kg remains ({remaining_fill:.0f}% fill)')

        truck.load += collected_load
        self.total_collected += 1
        self.add_log(msg, 'collect')
        return collected_load

    # ── Advance truck to next route stop ──────────────────
    def advance_truck(self, t):
        # Skip bins no longer urgent or not assigned to this truck
        while t.route:
            b = self.get_bin(t.route[0])
            if b and b.is_urgent() and b.assigned_to == t.id:
                break
            if b: b.assigned_to = None
            t.route.pop(0)

        if not t.route:
            # Before returning, check if any critical bin (>=90%) is unassigned
            # and truck has capacity — absorb it immediately without depot trip
            if t.remaining_cap() >= 5.0:
                critical = [b for b in self.bins
                            if b.assigned_to is None
                            and b.fill >= 90.0
                            and b.is_urgent()]
                if critical:
                    # Sort by fill descending — highest first
                    critical.sort(key=lambda x: -x.fill)
                    new_route = self.greedy_route(
                        t.x, t.y, critical, t.remaining_cap())
                    if new_route:
                        t.route = new_route
                        for bid in new_route:
                            rb = self.get_bin(bid)
                            if rb: rb.assigned_to = t.id
                        t.target = new_route[0]
                        t.status = 'moving'
                        self.add_log(
                            f'{t.name} absorbed critical bin(s) before depot',
                            'dispatch')
                        return

            # Route empty and no critical bins — return to depot
            at_depot = (abs(t.x - DEPOT['x']) < 0.1 and
                        abs(t.y - DEPOT['y']) < 0.1)
            if at_depot:
                t.load   = 0.0
                t.status = 'idle'
                t.target = None
            else:
                t.status = 'returning'
                t.target = None
            return
        t.target = t.route[0]
        t.status = 'moving'

    # ── Check & trigger dispatch ───────────────────────────
    def check_dispatch(self):
        free_urgent = [b for b in self.bins
                       if b.is_urgent() and b.assigned_to is None]

        # ── CRITICAL: bins at 90%+ dispatch immediately (no threshold wait)
        critical_free = [b for b in free_urgent if b.priority() >= 5.0]
        if critical_free:
            # Force dispatch even if only 1 bin
            pass   # fall through to dispatch logic below
        elif len(free_urgent) < CFG['DISPATCH_THRESHOLD']:
            return   # not enough bins yet — wait

        # Try assigning to existing trucks first
        for t in self.trucks:
            if not t.is_available(): continue
            cap = t.remaining_cap()
            new_bins = [b for b in free_urgent if b.assigned_to is None]
            if not new_bins: continue

            already = [self.get_bin(bid) for bid in t.route
                       if self.get_bin(bid) and self.get_bin(bid).is_urgent()]
            combined = [b for b in already if b] + new_bins
            new_route = self.greedy_route(t.x, t.y, combined, cap)

            if len(new_route) > len([b for b in already if b]):
                for bid in t.route:
                    ob = self.get_bin(bid)
                    if ob: ob.assigned_to = None
                t.route = new_route
                for bid in new_route:
                    ob = self.get_bin(bid)
                    if ob: ob.assigned_to = t.id
                if t.status == 'idle':
                    self.advance_truck(t)
                else:
                    self.reroute_flash = 2.0
                    self.add_log(f'{t.name} RE-ROUTED → {len(new_route)} bins', 'reroute')
                free_urgent = [b for b in self.bins
                               if b.is_urgent() and b.assigned_to is None]

        # Still unassigned urgent bins → dispatch new truck
        still_free = [b for b in self.bins
                      if b.is_urgent() and b.assigned_to is None]
        if still_free and len(self.trucks) < CFG['MAX_TRUCKS']:
            t = Truck(len(self.trucks) + 1)
            self.trucks.append(t)
            route = self.greedy_route(t.x, t.y, still_free, CFG['TRUCK_CAPACITY'])
            t.route = route
            for bid in route:
                ob = self.get_bin(bid)
                if ob: ob.assigned_to = t.id
            t.status = 'moving'
            self.advance_truck(t)
            self.add_log(
                f'{t.name} DISPATCHED ({len(still_free)} urgent bins)', 'dispatch')

    # ── Dynamic re-route when bin becomes urgent mid-run ──
    def check_new_urgent(self):
        for b in self.bins:
            if b.assigned_to is not None: continue
            if not b.is_urgent(): continue

            is_critical = b.priority() >= 5.0   # overflow or MTU=0

            # Find nearest available truck with capacity
            nearest, nd = None, 1e9
            for t in self.trucks:
                if not t.is_available(): continue
                if t.remaining_cap() < 0.5: continue
                last_rr = getattr(t, '_last_reroute', -999)
                # Critical bins bypass debounce — always get re-routed
                if not is_critical and self.sim_time - last_rr < 5.0: continue
                d = self.dist(t.x, t.y, b.x, b.y)
                if d < nd: nd = d; nearest = t

            if nearest:
                remaining_bins = []
                for bid in nearest.route:
                    rb = self.get_bin(bid)
                    if rb and rb.is_urgent() and rb.assigned_to == nearest.id:
                        remaining_bins.append(rb)

                for bid in nearest.route:
                    rb = self.get_bin(bid)
                    if rb: rb.assigned_to = None
                nearest.route = []

                remaining_bins.append(b)

                new_route = self.greedy_route(
                    nearest.x, nearest.y,
                    remaining_bins,
                    nearest.remaining_cap()
                )

                nearest.route = new_route
                for bid in new_route:
                    rb = self.get_bin(bid)
                    if rb: rb.assigned_to = nearest.id

                nearest._last_reroute = self.sim_time

                if nearest.status == 'idle':
                    self.advance_truck(nearest)
                else:
                    if new_route:
                        nearest.target = new_route[0]
                        nearest.status = 'moving'

                self.reroute_flash = 2.0
                names = [self.get_bin(bid).name for bid in new_route
                         if self.get_bin(bid)]
                prefix = '🚨 CRITICAL' if is_critical else ''
                self.add_log(
                    f'{prefix}{b.name} urgent → {nearest.name} re-routed {names}',
                    'reroute')

            elif is_critical and len(self.trucks) < CFG['MAX_TRUCKS']:
                # No available truck — dispatch a new one for this critical bin
                t = Truck(len(self.trucks) + 1)
                self.trucks.append(t)
                route = self.greedy_route(t.x, t.y, [b], CFG['TRUCK_CAPACITY'])
                t.route = route
                for bid in route:
                    ob = self.get_bin(bid)
                    if ob: ob.assigned_to = t.id
                t.status = 'moving'
                self.advance_truck(t)
                self.add_log(
                    f'🚨 {t.name} EMERGENCY dispatch → {b.name} (overflow!)',
                    'dispatch')

    # ── On-the-way collection during return (Change 5) ────
    def check_onway_collection(self, truck):
        """
        Change 5: While returning to depot, collect any urgent bin
        that lies close to the truck's direct path back.
        """
        if truck.remaining_cap() < 1.0: return
        depot_x, depot_y = DEPOT['x'], DEPOT['y']

        candidates = [b for b in self.bins
                      if b.is_urgent() and b.assigned_to is None
                      and truck.remaining_cap() >= 0.5]

        for b in candidates:
            # Check if bin is near the straight line from truck → depot
            # Distance from point (b.x, b.y) to line segment truck→depot
            line_len = self.dist(truck.x, truck.y, depot_x, depot_y)
            if line_len < 0.01: continue
            # Project b onto the line
            t_param = ((b.x - truck.x)*(depot_x - truck.x) +
                       (b.y - truck.y)*(depot_y - truck.y)) / (line_len**2)
            t_param = max(0, min(1, t_param))
            proj_x = truck.x + t_param * (depot_x - truck.x)
            proj_y = truck.y + t_param * (depot_y - truck.y)
            perp_dist = self.dist(b.x, b.y, proj_x, proj_y)

            if perp_dist <= CFG['ONWAY_RADIUS']:
                # Divert truck to collect this bin on the way
                b.assigned_to = truck.id
                truck.route.insert(0, b.id)
                truck.target = b.id
                truck.status = 'moving'
                self.reroute_flash = 1.5
                self.add_log(
                    f'{truck.name} ON-WAY: collecting {b.name}', 'reroute')
                break   # one at a time, re-evaluate after each

    # ── Main update loop ───────────────────────────────────
    def update(self, dt):
        if self.paused: return
        real_dt = dt * self.speed
        self.sim_time += real_dt
        self.reroute_flash = max(0, self.reroute_flash - real_dt)

        # Optional: update Bin-01 from ThingSpeak (non-blocking, best-effort)
        if self._thingspeak_cfg is not None:
            now_real = time.time()
            if now_real - self._last_thingspeak_poll_real >= self._thingspeak_cfg.poll_seconds:
                self._last_thingspeak_poll_real = now_real
                reading = fetch_thingspeak_last(self._thingspeak_cfg)
                if reading:
                    b1 = self.get_bin(1)
                    if b1:
                        # Bin depth (hardcoded to 270mm for distance->fill% conversion)
                        depth_mm = 270.0
                        print(f"[BIN-01] Applying external sensor reading: distance_mm={reading.get('distance_mm')}, load_g={reading.get('load_g')}, temp_c={reading.get('temp_c')}, depth_mm={depth_mm}")
                        try:
                            ohm_min = float(os.environ.get("SW_BIN01_DECAY_OHM_MIN", "") or "nan")
                        except Exception:
                            ohm_min = float("nan")
                        try:
                            ohm_max = float(os.environ.get("SW_BIN01_DECAY_OHM_MAX", "") or "nan")
                        except Exception:
                            ohm_max = float("nan")
                        if not np.isfinite(ohm_min):
                            ohm_min = 1000.0
                        if not np.isfinite(ohm_max):
                            ohm_max = 1000000.0

                        b1.apply_external_sensor_reading(
                            ts_iso=reading.get("created_at"),
                            distance_mm=reading.get("distance_mm"),
                            gas_ohm=reading.get("gas_ohm"),
                            temp_c=reading.get("temp_c"),
                            humidity_pct=reading.get("humidity_pct"),
                            load_g=reading.get("load_g"),
                            bin_depth_mm=depth_mm,
                            decay_ohm_min=ohm_min,
                            decay_ohm_max=ohm_max,
                        )

        # Update all bins
        for b in self.bins:
            # If this bin is externally driven, do not simulate its fill creep.
            if getattr(b, "external_mode", False):
                # Still keep "time since collection" moving for UI
                b.hours_since_collection += real_dt / 3600.0
                b.pulse += real_dt * 2.5
            else:
                b.update(real_dt)
            b.save_history(self.sim_time)

        # Run ML predictions periodically
        if self.sim_time - self.last_ml_run >= CFG['ML_PREDICT_INTERVAL']:
            self.last_ml_run = self.sim_time
            self.run_ml_predictions()
            # After ML runs, check if any ML-urgent bins need dispatch
            ml_urgent_free = [b for b in self.bins
                              if b.is_urgent_ml() and b.assigned_to is None]
            if len(ml_urgent_free) >= CFG['DISPATCH_THRESHOLD']:
                self.check_dispatch()

        # Update trucks
        for t in self.trucks:

            # ── COLLECTING ──────────────────────────────
            if t.status == 'collecting':
                t.collect_timer -= real_dt
                if t.collect_timer <= 0:
                    b = self.get_bin(t.target)
                    if b:
                        self.collect_bin(t, b)
                    
                    # Only pop from route if bin is fully collected or no longer urgent
                    # For partial collections, keep bin in route if it's still urgent
                    if t.route and t.route[0] == t.target:
                        target_bin = self.get_bin(t.target)
                        # Pop only if:
                        # 1. Bin is fully collected (no longer assigned to us), OR
                        # 2. Bin is no longer urgent
                        if not target_bin or target_bin.assigned_to != t.id or not target_bin.is_urgent():
                            t.route.pop(0)
                        # else: keep in route for re-collection after refill

                    if t.remaining_cap() < 1.0:
                        for bid in t.route:
                            ob = self.get_bin(bid)
                            if ob: ob.assigned_to = None
                        t.route = []
                        t.status = 'returning'
                        t.target = None
                        self.add_log(f'{t.name} FULL → returning to depot', 'warn')
                    else:
                        self.advance_truck(t)

            # ── RETURNING TO DEPOT ──────────────────────
            elif t.status == 'returning':
                self.check_onway_collection(t)

                if t.status == 'moving':
                    pass
                else:
                    dx = DEPOT['x'] - t.x
                    dy = DEPOT['y'] - t.y
                    d  = math.sqrt(dx*dx + dy*dy)
                    step = CFG['TRUCK_SPEED'] * self.speed * dt
                    if d < step + 0.05:
                        t.x, t.y = DEPOT['x'], DEPOT['y']
                        t.load   = 0.0
                        t.status = 'idle'
                        t.trail.clear()
                        self.add_log(f'{t.name} emptied at depot', 'info')
                        self.check_dispatch()
                    else:
                        ratio = step / d
                        t.x += dx * ratio
                        t.y += dy * ratio
                        t.trail.append((t.x, t.y))
                        t.total_dist += step

            # ── MOVING TO TARGET ────────────────────────
            elif t.status == 'moving' and t.target:
                b = self.get_bin(t.target)
                if b is None or (not b.is_urgent() and b.assigned_to == t.id):
                    if b: b.assigned_to = None
                    t.route.pop(0) if t.route else None
                    self.advance_truck(t)
                    continue
                dx = b.x - t.x; dy = b.y - t.y
                d  = math.sqrt(dx*dx + dy*dy)
                step = CFG['TRUCK_SPEED'] * self.speed * dt
                if d < step + 0.05:
                    t.x, t.y = b.x, b.y
                    t.status = 'collecting'
                    t.collect_timer = CFG['COLLECT_TIME']
                    self.add_log(
                        f'{t.name} arrived {b.name} (fill:{b.fill:.0f}%)', 'move')
                else:
                    ratio = step / d
                    t.x += dx * ratio
                    t.y += dy * ratio
                    t.trail.append((t.x, t.y))
                    t.total_dist += step

            # ── IDLE — return to depot if not already there ──
            elif t.status == 'idle':
                at_depot = (abs(t.x - DEPOT['x']) < 0.1 and
                            abs(t.y - DEPOT['y']) < 0.1)
                if not at_depot:
                    t.status = 'returning'

        # Periodic dispatch check
        if self.sim_time - self.last_dispatch >= CFG['DISPATCH_INTERVAL']:
            self.last_dispatch = self.sim_time
            self.check_dispatch()

        # Continuous re-route for new urgent bins
        self.check_new_urgent()

        # Immediate dispatch when >= DISPATCH_THRESHOLD urgent bins unassigned
        urgent_free = [b for b in self.bins
                       if b.is_urgent() and b.assigned_to is None]
        if len(urgent_free) >= CFG['DISPATCH_THRESHOLD']:
            if self.sim_time - self.last_dispatch > 3.0:
                self.last_dispatch = self.sim_time
                self.check_dispatch()

        # ── CRITICAL OVERRIDE: any bin at 90%+ unassigned → force dispatch ──
        # Also preempts trucks currently moving to lower-priority bins
        for b in self.bins:
            if b.assigned_to is not None: continue
            if b.fill < 90.0: continue
            # Force immediate dispatch regardless of debounce
            self.last_dispatch = self.sim_time
            self.check_dispatch()
            # If still unassigned after check_dispatch, preempt nearest moving truck
            if b.assigned_to is None:
                best_truck = None
                best_score = -1
                for t in self.trucks:
                    if t.status not in ('moving', 'idle'): continue
                    if t.remaining_cap() < 1.0: continue
                    # Score = truck is better if its current target is lower priority
                    curr_target_prio = 0.0
                    if t.target:
                        ct = self.get_bin(t.target)
                        if ct: curr_target_prio = ct.priority()
                    # Only preempt if our critical bin has higher priority
                    if b.priority() > curr_target_prio:
                        score = t.remaining_cap()
                        if score > best_score:
                            best_score = score
                            best_truck = t
                if best_truck:
                    # Insert critical bin at front of this truck's route
                    remaining = []
                    for bid in best_truck.route:
                        rb = self.get_bin(bid)
                        if rb and rb.is_urgent() and rb.assigned_to == best_truck.id:
                            remaining.append(rb)
                    for bid in best_truck.route:
                        rb = self.get_bin(bid)
                        if rb: rb.assigned_to = None
                    remaining.append(b)
                    new_route = self.greedy_route(
                        best_truck.x, best_truck.y, remaining,
                        best_truck.remaining_cap())
                    best_truck.route = new_route
                    for bid in new_route:
                        rb = self.get_bin(bid)
                        if rb: rb.assigned_to = best_truck.id
                    if new_route:
                        best_truck.target = new_route[0]
                        best_truck.status = 'moving'
                    self.reroute_flash = 2.0
                    self.add_log(
                        f'🚨 {b.name} {b.fill:.0f}% PREEMPT → {best_truck.name}',
                        'dispatch')
            break  # handle one critical bin per frame


# ============================================================
#  VISUALIZER
# ============================================================
class Visualizer:
    def __init__(self, sim: Simulation):
        if not USE_MPL:
            raise RuntimeError(
                "Visualizer requires matplotlib. Set SW_ENABLE_MPL=1 or run as __main__."
            )
        self.sim = sim

        plt.rcParams.update({
            'figure.facecolor':  '#070d1a',
            'axes.facecolor':    '#0b1628',
            'axes.edgecolor':    '#1a3a5c',
            'text.color':        '#c8e0f0',
            'axes.labelcolor':   '#c8e0f0',
            'xtick.color':       '#4a6a8a',
            'ytick.color':       '#4a6a8a',
            'grid.color':        '#1a3a5c',
            'grid.linestyle':    '--',
            'grid.linewidth':    0.5,
        })

        self.fig = plt.figure(figsize=(16, 9), facecolor='#070d1a')
        self.fig.canvas.manager.set_window_title(
            'Smart Waste Optimization & Collection System — PSG iTech')

        gs = GridSpec(3, 3, figure=self.fig,
                      left=0.01, right=0.99, top=0.94, bottom=0.06,
                      wspace=0.28, hspace=0.45)

        self.ax_map   = self.fig.add_subplot(gs[:, :2])
        self.ax_fills = self.fig.add_subplot(gs[0, 2])
        self.ax_truck = self.fig.add_subplot(gs[1, 2])
        self.ax_log   = self.fig.add_subplot(gs[2, 2])

        for ax in [self.ax_map, self.ax_fills, self.ax_truck, self.ax_log]:
            ax.set_facecolor('#0b1628')
            for spine in ax.spines.values():
                spine.set_edgecolor('#1a3a5c')

        self.fig.text(0.5, 0.97,
            'SMART WASTE OPTIMIZATION & COLLECTION SYSTEM — PSG iTech 2026',
            ha='center', va='top', fontsize=11, fontweight='bold',
            color='#00d4ff', fontfamily='monospace')

        self.fig.text(0.5, 0.005,
            '[SPACE] Pause  [+/-] Speed  [F] Force fill  [R] Reset  [Q] Quit',
            ha='center', va='bottom', fontsize=8,
            color='#4a6a8a', fontfamily='monospace')

        self.fig.canvas.mpl_connect('key_press_event', self.on_key)

        self._bin_patches   = {}
        self._bin_labels    = {}
        self._bin_pct       = {}
        self._bin_collected_count = {}
        self._truck_patches = {}
        self._truck_labels  = {}
        self._trail_lines   = {}
        self._route_lines   = {}
        self._pulse_circles = {}

        self._setup_map()
        self._setup_side_panels()

    # ── Map setup ──────────────────────────────────────────
    def _setup_map(self):
        ax = self.ax_map
        ax.set_xlim(-0.5, 12.5)
        ax.set_ylim(-0.5, 11.5)
        ax.set_aspect('equal')
        ax.grid(True, alpha=0.25)
        ax.set_title('LIVE ROUTE MAP  (bins refill after collection)',
                     color='#00d4ff', fontfamily='monospace', fontsize=9, pad=8)

        # Depot
        ax.plot(DEPOT['x'], DEPOT['y'], '*', color='#ffd700',
                markersize=18, zorder=10,
                markeredgecolor='#ffffff', markeredgewidth=0.5)
        ax.text(DEPOT['x'], DEPOT['y'] - 0.6, 'DEPOT',
                ha='center', fontsize=7, color='#ffd700',
                fontfamily='monospace', zorder=11)

        # Bins
        for b in self.sim.bins:
            patch = plt.Rectangle((b.x - 0.22, b.y - 0.22), 0.44, 0.44,
                                   color=b.color(), zorder=5,
                                   linewidth=1, edgecolor='#ffffff88')
            ax.add_patch(patch)
            self._bin_patches[b.id] = patch

            lbl = ax.text(b.x, b.y + 0.32, b.name,
                          ha='center', fontsize=6,
                          color='#ffffffcc', fontfamily='monospace', zorder=6)
            self._bin_labels[b.id] = lbl

            pct = ax.text(b.x, b.y - 0.38, f'{b.fill:.0f}%',
                          ha='center', fontsize=5.5, color='#aaaaaa',
                          fontfamily='monospace', zorder=6)
            self._bin_pct[b.id] = pct

            cnt = ax.text(b.x + 0.28, b.y + 0.28, '',
                          ha='center', fontsize=5, color='#ffd700',
                          fontfamily='monospace', zorder=7)
            self._bin_collected_count[b.id] = cnt

            circ = Circle((b.x, b.y), 0.35, fill=False,
                           edgecolor='#ff3a5c', linewidth=1.5,
                           alpha=0.0, zorder=4)
            ax.add_patch(circ)
            self._pulse_circles[b.id] = circ

        # Time & status texts
        self._time_text = ax.text(0.01, 0.98, '',
            transform=ax.transAxes, fontsize=10,
            color='#00d4ff', fontfamily='monospace', va='top', fontweight='bold')
        self._speed_text = ax.text(0.99, 0.98, '',
            transform=ax.transAxes, fontsize=8,
            color='#4a6a8a', fontfamily='monospace', va='top', ha='right')
        self._reroute_text = ax.text(0.5, 0.5, '',
            transform=ax.transAxes, fontsize=15,
            color='#ffe600', fontfamily='monospace',
            va='center', ha='center', fontweight='bold',
            bbox=dict(boxstyle='round,pad=0.4',
                      facecolor='#1a1a00', edgecolor='#ffe600', alpha=0.0),
            zorder=20)

        self._status_text = self.fig.text(
            0.01, 0.025, '', fontsize=8,
            color='#ffd700', fontfamily='monospace')

        # Trucks (pre-create, hidden until dispatched)
        for i in range(CFG['MAX_TRUCKS']):
            color = TRUCK_COLORS[i]
            patch = plt.Rectangle((0, 0), 0.38, 0.24,
                                   color=color, zorder=9,
                                   linewidth=0.5, edgecolor='#000000aa',
                                   visible=False)
            ax.add_patch(patch)
            self._truck_patches[i+1] = patch

            lbl = ax.text(0, 0, '', ha='center', fontsize=6,
                          color='#000000', fontweight='bold',
                          fontfamily='monospace', zorder=10, visible=False)
            self._truck_labels[i+1] = lbl

            trail_line, = ax.plot([], [], '-', color=color,
                                  alpha=0.35, linewidth=2.0, zorder=3)
            self._trail_lines[i+1] = trail_line

            route_line, = ax.plot([], [], '--', color=color,
                                  alpha=0.45, linewidth=1.2, zorder=2)
            self._route_lines[i+1] = route_line

        self._collect_ring = Circle((0, 0), 0.45, fill=False,
                                    edgecolor='#ffffff', linewidth=2,
                                    alpha=0.0, zorder=8)
        ax.add_patch(self._collect_ring)

        # Legend
        legend_handles = [
            mpatches.Patch(color='#00cc66', label='Normal'),
            mpatches.Patch(color='#ff9500', label='Warning (>60%)'),
            mpatches.Patch(color='#ff00ff', label='ML Urgent (proactive)'),
            mpatches.Patch(color='#ff3a5c', label='Threshold Urgent (no ML)'),
            plt.Line2D([0],[0], marker='*', color='#ffd700',
                       markersize=9, linestyle='None', label='Depot'),
        ]
        ax.legend(handles=legend_handles, loc='lower right',
                  facecolor='#0b1628', edgecolor='#1a3a5c',
                  labelcolor='#c8e0f0', fontsize=7, framealpha=0.9)

    # ── Side panels ────────────────────────────────────────
    def _setup_side_panels(self):
        # Fill bars — 20 bins now
        ax = self.ax_fills
        ax.set_title('BIN FILL LEVELS', color='#00d4ff',
                     fontfamily='monospace', fontsize=8, pad=5)
        ax.set_xlim(0, 100)
        ax.set_ylim(-0.5, CFG['NUM_BINS'] - 0.5)
        ax.set_xlabel('Fill %', fontsize=7)
        ax.tick_params(labelsize=5.5)
        ax.axvline(x=CFG['FILL_URGENT'], color='#ff3a5c',
                   linewidth=0.8, linestyle='--', alpha=0.7)
        ax.axvline(x=CFG['FILL_WARN'], color='#ff9500',
                   linewidth=0.8, linestyle='--', alpha=0.7)
        self._fill_bars = ax.barh(
            range(CFG['NUM_BINS']),
            [b.fill for b in self.sim.bins],
            color=[b.color() for b in self.sim.bins],
            height=0.65, edgecolor='#00000033'
        )
        ax.set_yticks(range(CFG['NUM_BINS']))
        ax.set_yticklabels([b.name for b in self.sim.bins],
                           fontsize=5.5, fontfamily='monospace')

        # Truck status
        ax2 = self.ax_truck
        ax2.set_title('TRUCK STATUS', color='#00d4ff',
                      fontfamily='monospace', fontsize=8, pad=5)
        ax2.axis('off')
        self._truck_status_texts = []
        for i in range(CFG['MAX_TRUCKS']):
            t = ax2.text(0.02, 0.95 - i * 0.24, '',
                         transform=ax2.transAxes,
                         fontsize=8, fontfamily='monospace',
                         color=TRUCK_COLORS[i], va='top')
            self._truck_status_texts.append(t)

        # Event log
        ax3 = self.ax_log
        ax3.set_title('EVENT LOG', color='#00d4ff',
                      fontfamily='monospace', fontsize=8, pad=5)
        ax3.axis('off')
        self._log_texts = []
        for i in range(16):
            lt = ax3.text(0.02, 0.97 - i * 0.060, '',
                          transform=ax3.transAxes,
                          fontsize=6, fontfamily='monospace',
                          color='#4a6a8a', va='top')
            self._log_texts.append(lt)

    # ── Draw one frame ─────────────────────────────────────
    def draw_frame(self, frame):
        sim = self.sim

        # Bins
        for b in sim.bins:
            p = self._bin_patches[b.id]
            p.set_color(b.color())

            # Show fill% + ML predicted MTU if active
            if b.ml_active and b.ml_predicted_mtu is not None:
                self._bin_pct[b.id].set_text(
                    f'{b.fill:.0f}%\n[{b.ml_predicted_mtu:.0f}m]')
            else:
                self._bin_pct[b.id].set_text(f'{b.fill:.0f}%')

            cnt_text = self._bin_collected_count[b.id]
            cnt_text.set_text(f'×{b.times_collected}' if b.times_collected > 0 else '')

            # Pulse ring — magenta for ML urgent, red for threshold (no-ML mode only)
            circ = self._pulse_circles[b.id]
            if b.ml_active and b.ml_urgent:
                pulse_a = 0.3 + 0.3 * math.sin(b.pulse)
                pulse_r = 0.3 + 0.15 * abs(math.sin(b.pulse))
                circ.set_alpha(pulse_a)
                circ.set_radius(pulse_r)
                circ.set_edgecolor('#ff00ff')
            elif not b.ml_active and b.is_threshold_crossed():
                pulse_a = 0.3 + 0.3 * math.sin(b.pulse)
                pulse_r = 0.3 + 0.15 * abs(math.sin(b.pulse))
                circ.set_alpha(pulse_a)
                circ.set_radius(pulse_r)
                circ.set_edgecolor('#ff3a5c')
            else:
                circ.set_alpha(0.0)

        # Trucks
        for t in sim.trucks:
            w, h = 0.38, 0.24
            p = self._truck_patches[t.id]
            p.set_xy((t.x - w/2, t.y - h/2))
            p.set_visible(True)

            lbl = self._truck_labels[t.id]
            lbl.set_position((t.x, t.y))
            lbl.set_text(f'T{t.id}')
            lbl.set_visible(True)

            # Trail
            tr = self._trail_lines[t.id]
            if len(t.trail) > 1:
                tr.set_data([p[0] for p in t.trail], [p[1] for p in t.trail])
            else:
                tr.set_data([], [])

            # Route preview
            rl = self._route_lines[t.id]
            rxs, rys = [t.x], [t.y]
            for bid in t.route:
                rb = sim.get_bin(bid)
                if rb:
                    rxs.append(rb.x); rys.append(rb.y)
            # Add depot at end if returning
            if t.status == 'returning':
                rxs.append(DEPOT['x']); rys.append(DEPOT['y'])
            rl.set_data(rxs, rys)

        # Collecting ring
        collecting_truck = next((t for t in sim.trucks
                                  if t.status == 'collecting'), None)
        if collecting_truck:
            b = sim.get_bin(collecting_truck.target)
            if b:
                prog = 1.0 - (collecting_truck.collect_timer / CFG['COLLECT_TIME'])
                self._collect_ring.center = (b.x, b.y)
                self._collect_ring.set_alpha(0.8)
                self._collect_ring.set_radius(0.28 + 0.2 * prog)
                self._collect_ring.set_edgecolor(collecting_truck.color)
        else:
            self._collect_ring.set_alpha(0.0)

        # Re-route flash
        if sim.reroute_flash > 0:
            alpha = min(1.0, sim.reroute_flash)
            self._reroute_text.set_text('⚡ RE-ROUTING ⚡')
            self._reroute_text.set_alpha(alpha)
            self._reroute_text.get_bbox_patch().set_alpha(alpha * 0.8)
        else:
            self._reroute_text.set_alpha(0.0)
            self._reroute_text.get_bbox_patch().set_alpha(0.0)

        # Time / speed / status
        status_str = '⏸ PAUSED' if sim.paused else '▶ RUNNING'
        self._time_text.set_text(f'T+{int(sim.sim_time):>4}s  {status_str}')
        self._speed_text.set_text(f'Speed: {sim.speed:.1f}x')

        urgent_n = sum(1 for b in sim.bins if b.is_urgent())
        normal_n = CFG['NUM_BINS'] - urgent_n
        self._status_text.set_text(
            f'Bins: {CFG["NUM_BINS"]}  |  Urgent: {urgent_n}  |  Normal: {normal_n}  |  '
            f'Collections: {sim.total_collected}  |  Trucks: {len(sim.trucks)}  |  '
            f'Dispatch when ≥{CFG["DISPATCH_THRESHOLD"]} urgent  |  T+{int(sim.sim_time)}s'
        )

        # Fill bars
        for i, b in enumerate(sim.bins):
            self._fill_bars[i].set_width(b.fill)
            self._fill_bars[i].set_color(b.color())

        # Truck status panel
        for i, txt in enumerate(self._truck_status_texts):
            if i < len(sim.trucks):
                t = sim.trucks[i]
                cap_pct = t.load / CFG['TRUCK_CAPACITY'] * 100
                filled  = int(cap_pct / 10)
                bar     = '█' * filled + '░' * (10 - filled)
                dest = ''
                if t.target:
                    rb = sim.get_bin(t.target)
                    dest = f'→ {rb.name}' if rb else ''
                elif t.status == 'returning':
                    dest = '→ DEPOT'
                partial  = f' ({t.partial_note})' if t.partial_note else ''
                ml_label = ' [ML]' if sim.ml_enabled else ''
                txt.set_text(
                    f'{t.name} [{t.status.upper():<10}]{partial}{ml_label}\n'
                    f'  Load: {t.load:.1f}/{CFG["TRUCK_CAPACITY"]}kg\n'
                    f'  [{bar}]{cap_pct:>4.0f}%  {dest}'
                )
                txt.set_color(TRUCK_COLORS[i])
            else:
                txt.set_text(f'Truck-{i+1}: [STANDBY]')
                txt.set_color('#2a3a4a')

        # Event log
        log_list = list(sim.log)
        colors = {
            'dispatch': '#00d4ff',
            'collect':  '#00ff88',
            'warn':     '#ff9500',
            'reroute':  '#ffe600',
            'info':     '#4a7a9a',
            'move':     '#5a8a9a',
        }
        for i, lt in enumerate(self._log_texts):
            if i < len(log_list):
                entry = log_list[i]
                kind = 'info'
                if 'DISPATCHED' in entry:                      kind = 'dispatch'
                elif 'collect' in entry or 'PARTIAL' in entry: kind = 'collect'
                elif 'FULL' in entry or 'emptied' in entry:    kind = 'warn'
                elif 'RE-ROUTED' in entry or 'urgent' in entry \
                     or 'ON-WAY' in entry:                     kind = 'reroute'
                elif 'arrived' in entry:                       kind = 'move'
                lt.set_text(entry)
                lt.set_color(colors.get(kind, '#4a6a8a'))
            else:
                lt.set_text('')

        return []

    # ── Keyboard ───────────────────────────────────────────
    def on_key(self, event):
        sim = self.sim
        if event.key == ' ':
            sim.paused = not sim.paused

        elif event.key in ('+', '='):
            sim.speed = min(10.0, sim.speed + 0.5)

        elif event.key == '-':
            sim.speed = max(0.25, sim.speed - 0.5)

        elif event.key in ('f', 'F'):
            # Force a bin to become urgent
            avail = [b for b in sim.bins if not b.is_urgent()]
            if avail:
                b = random.choice(avail)
                b.fill  = 85 + random.random() * 10
                b.load  = 16 + random.random() * 3
                b.decay = 0.65 + random.random() * 0.2
                sim.add_log(f'{b.name} FORCE FILLED → {b.fill:.0f}%', 'warn')

        elif event.key in ('r', 'R'):
            self._restart()

        elif event.key in ('q', 'Q'):
            plt.close('all')

    def _restart(self):
        sim = self.sim
        sim.bins            = [Bin(d) for d in BIN_DEFS]
        sim.trucks          = []
        sim.sim_time        = 0.0
        sim.last_dispatch   = -999.0
        sim.total_collected = 0
        sim.paused          = False
        sim.log             = collections.deque(maxlen=16)
        sim.reroute_flash   = 0.0
        sim.add_log('System RESET. Monitoring 20 bins...', 'info')
        for i in range(1, CFG['MAX_TRUCKS'] + 1):
            self._truck_patches[i].set_visible(False)
            self._truck_labels[i].set_visible(False)
            self._trail_lines[i].set_data([], [])
            self._route_lines[i].set_data([], [])
        self._collect_ring.set_alpha(0.0)
        # Reset bin patches
        for b in sim.bins:
            self._bin_patches[b.id].set_color(b.color())
            self._bin_pct[b.id].set_text(f'{b.fill:.0f}%')
            self._bin_collected_count[b.id].set_text('')


# ============================================================
#  MAIN
# ============================================================
def main():
    print("""
============================================================
  SMART WASTE OPTIMIZATION AND COLLECTION SYSTEM
  Python Animated Simulation  —  PSG iTech 2026
============================================================
  NEW IN THIS VERSION:
  1. Bins REFILL after every collection (continuous cycle)
  2. Partial collection — truck takes only what fits,
     remaining waste stays in the bin
  3. 20 bins on the map
  4. Truck dispatches when >= 2 bins are urgent
  5. On return to depot, truck collects nearby urgent bins

  Controls:
  [SPACE]  Pause / Resume
  [+/-]    Speed up / Slow down
  [F]      Force a random bin urgent NOW
  [R]      Reset simulation
  [Q]      Quit
============================================================
""")

    sim = Simulation()
    sim.add_log('System online. Monitoring 20 bins.', 'info')
    sim.add_log(f'Dispatching when >= {CFG["DISPATCH_THRESHOLD"]} bins urgent.', 'info')

    viz = Visualizer(sim)

    last_time = [time.time()]

    def update_frame(frame):
        now = time.time()
        dt  = now - last_time[0]
        last_time[0] = now
        dt  = min(dt, 0.05)
        sim.update(dt)
        viz.draw_frame(frame)
        return []

    ani = animation.FuncAnimation(
        viz.fig,
        update_frame,
        interval=33,
        blit=False,
        cache_frame_data=False,
    )

    plt.show()


if __name__ == '__main__':
    main()