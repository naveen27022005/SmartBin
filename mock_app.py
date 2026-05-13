import base64
import os
import json
from flask import Flask, jsonify, render_template, send_file
from io import BytesIO
import matplotlib.pyplot as plt
import numpy as np

# Mock simulation data for testing the map
MOCK_BINS = [
    {"id": 1, "name": "Market Bin 1", "x": 11.0168, "y": 76.9558, "fill_percent": 85.0, "location_type": 1, "assigned_to": None, "ml_urgent": True},
    {"id": 2, "name": "Market Bin 2", "x": 11.0172, "y": 76.9562, "fill_percent": 45.0, "location_type": 1, "assigned_to": None, "ml_urgent": False},
    {"id": 3, "name": "Residential Bin 1", "x": 11.0155, "y": 76.9545, "fill_percent": 92.0, "location_type": 2, "assigned_to": 1, "ml_urgent": True},
    {"id": 4, "name": "Residential Bin 2", "x": 11.0148, "y": 76.9538, "fill_percent": 67.0, "location_type": 2, "assigned_to": None, "ml_urgent": False},
    {"id": 5, "name": "Office Bin 1", "x": 11.0185, "y": 76.9575, "fill_percent": 78.0, "location_type": 3, "assigned_to": None, "ml_urgent": True},
    {"id": 6, "name": "Office Bin 2", "x": 11.0192, "y": 76.9582, "fill_percent": 34.0, "location_type": 3, "assigned_to": None, "ml_urgent": False},
    {"id": 7, "name": "Hospital Bin 1", "x": 11.0135, "y": 76.9525, "fill_percent": 89.0, "location_type": 4, "assigned_to": 1, "ml_urgent": True},
    {"id": 8, "name": "Hospital Bin 2", "x": 11.0128, "y": 76.9518, "fill_percent": 56.0, "location_type": 4, "assigned_to": None, "ml_urgent": False},
]

MOCK_TRUCKS = [
    {"id": 1, "name": "Truck 1", "x": 11.0160, "y": 76.9550, "status": "active", "assigned_bins": [3, 7]},
]

app = Flask(__name__)

@app.route('/')
def dashboard():
    return render_template('dashboard.html')

@app.route('/api/bins')
def api_bins():
    return jsonify(MOCK_BINS)

@app.route('/api/trucks')
def api_trucks():
    return jsonify(MOCK_TRUCKS)

@app.route('/api/sim-state')
def api_sim_state():
    return jsonify({
        "time": "10:30:00",
        "paused": False,
        "ml_enabled": True,
        "log_count": 45
    })

@app.route('/api/sim-snapshot')
def api_sim_snapshot():
    # Create a simple matplotlib figure for testing
    fig, ax = plt.subplots(figsize=(8, 6))
    ax.set_facecolor('#0b1220')
    fig.patch.set_facecolor('#0b1220')

    # Plot mock bin data
    for bin_data in MOCK_BINS:
        color = 'red' if bin_data['ml_urgent'] else 'green'
        ax.scatter(bin_data['x'], bin_data['y'], c=color, s=100, alpha=0.7)

    ax.set_title('Mock Simulation Snapshot', color='white')
    ax.set_xlabel('Longitude', color='white')
    ax.set_ylabel('Latitude', color='white')
    ax.tick_params(colors='white')

    buf = BytesIO()
    fig.savefig(buf, format='png', dpi=100, bbox_inches='tight')
    buf.seek(0)
    plt.close(fig)

    return send_file(buf, mimetype='image/png', max_age=0)

if __name__ == '__main__':
    print("Starting mock Flask server for map testing...")
    app.run(debug=True, host='127.0.0.1', port=5000)