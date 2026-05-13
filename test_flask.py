#!/usr/bin/env python
"""Test Flask app and snapshot endpoint."""

import sys
import os
from app import create_app

print("Creating Flask app...")
app = create_app()
print("[OK] Flask app created successfully")

print("\nTesting endpoints with test client...")
with app.test_client() as client:
    # First log in
    print("\n1. Testing login endpoint...")
    login_resp = client.post('/login', data={'email': 'test@test.com', 'password': 'test'})
    print(f"   Status: {login_resp.status_code}")
    print(f"   Redirects to: {login_resp.location if login_resp.status_code in [301, 302] else 'N/A'}")
    
    # Get the dashboard
    print("\n2. Testing dashboard endpoint...")
    dash_resp = client.get('/dashboard')
    print(f"   Status: {dash_resp.status_code}")
    print(f"   Content size: {len(dash_resp.data)} bytes")
    
    # Test snapshot endpoint
    print("\n3. Testing /api/sim-snapshot endpoint...")
    snapshot_resp = client.get('/api/sim-snapshot')
    print(f"   Status: {snapshot_resp.status_code}")
    print(f"   Content-Type: {snapshot_resp.content_type}")
    print(f"   Data size: {len(snapshot_resp.data)} bytes")
    
    if snapshot_resp.status_code == 200:
        # Check if it's a valid PNG
        if snapshot_resp.data[:8] == b'\x89PNG\r\n\x1a\n':
            print("   [OK] Valid PNG file returned")
        else:
            print(f"   [WARNING] Not a valid PNG. First 20 bytes: {snapshot_resp.data[:20]}")
    else:
        print(f"   [ERROR] Unexpected status code: {snapshot_resp.status_code}")
        print(f"   Response: {snapshot_resp.data[:200]}")
    
    # Test /api/state endpoint
    print("\n4. Testing /api/state endpoint...")
    state_resp = client.get('/api/state')
    print(f"   Status: {state_resp.status_code}")
    if state_resp.status_code == 200:
        data = state_resp.get_json()
        print(f"   Bins: {data['kpis']['total_bins']}")
        print(f"   Trucks: {len(data['trucks'])}")
        print(f"   Log entries: {len(data['log'])}")
    else:
        print(f"   [ERROR] Status {state_resp.status_code}")

print("\n[SUCCESS] All tests completed")
