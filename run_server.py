#!/usr/bin/env python
"""
Test script to start the Flask app with proper error handling.
"""
import sys
import traceback

try:
    print("=" * 60)
    print("Starting Smart Waste Dashboard...")
    print("=" * 60)
    
    from app import create_app
    print("✓ App module imported successfully")
    
    app = create_app()
    print("✓ Flask app created successfully")
    
    print("\nStarting server on http://127.0.0.1:5000")
    print("Press CTRL+C to quit\n")
    
    app.run(debug=True, host="127.0.0.1", port=5000, use_reloader=False)
    
except Exception as e:
    print("\n" + "=" * 60)
    print("ERROR OCCURRED:")
    print("=" * 60)
    traceback.print_exc()
    print("=" * 60)
    sys.exit(1)
