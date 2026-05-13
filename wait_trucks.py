#!/usr/bin/env python
"""Wait for bins to become urgent and trucks to dispatch."""
import requests
import time

BASE_URL = "http://127.0.0.1:5000"
s = requests.Session()

print("=" * 70)
print("WAITING FOR TRUCKS TO DISPATCH (watching for urgent bins)")
print("=" * 70)

# Login
r = s.post(f"{BASE_URL}/login", data={"email": "admin", "password": "pass"})

# Wait and poll
start_time = time.time()
max_wait = 120  # 2 minutes max

while time.time() - start_time < max_wait:
    r = s.get(f"{BASE_URL}/api/state")
    data = r.json()
    
    urgent_count = data['kpis']['urgent_bins']
    truck_count = data['kpis']['trucks_active']
    sim_time = data['meta']['sim_time']
    
    print(f"Sim time: {sim_time:7.1f}s | Urgent bins: {urgent_count:2d} | Active trucks: {truck_count} ", end='\r')
    
    if truck_count > 0:
        print(f"\n✓ TRUCKS DISPATCHED! Time: {sim_time:.1f}s")
        break
    
    time.sleep(0.5)
else:
    print(f"\n✗ Timeout - no trucks dispatched after {max_wait}s")

print("\n" + "=" * 70)
