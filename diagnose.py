#!/usr/bin/env python
"""Diagnostic script to verify simulation is running properly."""
import requests
import time

BASE_URL = "http://127.0.0.1:5000"
s = requests.Session()

print("=" * 60)
print("SMART WASTE SIMULATION DIAGNOSTICS")
print("=" * 60)

# Login first
print("\n1. Logging in...")
try:
    r = s.post(f"{BASE_URL}/login", data={"email": "admin", "password": "pass"})
    print("   [OK] Login successful")
except Exception as e:
    print(f"   [ERR] Login failed: {e}")
    exit(1)

# Get initial state
print("\n2. Getting initial simulation state...")
try:
    r = s.get(f"{BASE_URL}/api/state")
    data = r.json()
    t1 = data['meta']['sim_time']
    print(f"   [OK] Sim time: {t1:.2f}s")
    print(f"   [OK] ML enabled: {data['meta']['ml_enabled']}")
    print(f"   [OK] Paused: {data['meta']['paused']}")
    print(f"   [OK] Bins: {data['kpis']['total_bins']}")
    print(f"   [OK] Trucks: {data['kpis']['trucks_active']}")
    # Show Bin-01 external sensor fields if present
    b1 = next((b for b in data.get("bins", []) if b.get("id") == 1), None)
    if b1:
        sensor = b1.get("sensor") or {}
        if b1.get("external_mode"):
            print("   [OK] Bin-01 external mode: ON")
            print(f"     - ts: {sensor.get('ts')}")
            print(f"     - distance_mm: {sensor.get('distance_mm')}")
            print(f"     - gas_resistance_ohm: {sensor.get('gas_resistance_ohm')}")
            print(f"     - temperature_c: {sensor.get('temperature_c')}")
            print(f"     - humidity_pct: {sensor.get('humidity_pct')}")
            print(f"     - load_g: {sensor.get('load_g')}")
        else:
            print("   [OK] Bin-01 external mode: OFF (simulated)")
except Exception as e:
    print(f"   [ERR] Failed: {e}")
    exit(1)

# Wait
print("\n3. Waiting 3 seconds...")
time.sleep(3)

# Check if updated
print("\n4. Checking if simulation updated...")
try:
    r = s.get(f"{BASE_URL}/api/state")
    data = r.json()
    t2 = data['meta']['sim_time']
    delta = t2 - t1
    print(f"   Initial time: {t1:.2f}s")
    print(f"   Current time: {t2:.2f}s")
    print(f"   Delta: {delta:.2f}s")
    
    if delta > 0:
        print("   [OK] SIMULATION IS RUNNING!")
    else:
        print("   [ERR] SIMULATION NOT UPDATING")
        
    # Check bin urgency
    urgent_bins = [b for b in data['bins'] if b.get('status') in ['threshold_urgent', 'ml_urgent']]
    print(f"\n5. Checking bin urgency...")
    print(f"   Urgent bins: {len(urgent_bins)} of {len(data['bins'])}")
    print(f"   Trucks active: {data['kpis']['trucks_active']}")
    
    if len(urgent_bins) > 0:
        print(f"\n   Top urgent bins:")
        for b in urgent_bins[:3]:
            print(f"     - {b['name']}: fill={b['fill_percent']:.1f}%, status={b['status']}")
    else:
        print("\n   No urgent bins yet - trucks won't dispatch until >= 2 bins are urgent")
        print(f"   Bins will become urgent when fill >= 80%, load >= 15kg, or decay >= 0.60")
    
except Exception as e:
    print(f"   [ERR] Failed: {e}")

print("\n" + "=" * 60)
