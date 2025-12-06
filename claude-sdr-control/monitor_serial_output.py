#!/usr/bin/env python3
"""
Monitor raw serial output to see if ADS-B app logs aircraft data
"""

import serial
import time

print("Opening COM3 to monitor ADS-B output...")
ser = serial.Serial('COM3', baudrate=115200, timeout=0.1)

print("Monitoring for 10 seconds...")
print("(Looking for aircraft ICAO codes, callsigns, etc.)")
print("=" * 80)

start = time.time()
all_data = []

try:
    while time.time() - start < 10:
        if ser.in_waiting > 0:
            chunk = ser.read(ser.in_waiting)
            try:
                decoded = chunk.decode('utf-8', errors='ignore')
                if decoded.strip():  # Only print non-empty
                    print(decoded, end='', flush=True)
                    all_data.append(decoded)
            except:
                pass
        time.sleep(0.05)
finally:
    ser.close()

print("\n" + "=" * 80)
print(f"Total data received: {len(''.join(all_data))} chars")

# Look for patterns
combined = ''.join(all_data)
if combined:
    print("\nLooking for aircraft data patterns...")

    # ICAO codes (6 hex chars)
    import re
    icao_codes = re.findall(r'\b[0-9A-F]{6}\b', combined)
    if icao_codes:
        print(f"Possible ICAO codes: {set(icao_codes)}")

    # Lines with numbers (altitude, speed, etc.)
    lines = combined.split('\n')
    for line in lines[:20]:  # Show first 20 lines
        if line.strip() and any(c.isdigit() for c in line):
            print(f"  {line.strip()}")
else:
    print("No data received - ADS-B might not output to serial")
