#!/usr/bin/env python3
"""
Show ALL aircraft from PortaPack ADS-B log
"""

from src.claude_sdr.parsers.adsb import ADSBParser

ADSB_LOG = "E:/LOGS/ADSB.TXT"

print("=" * 80)
print("ALL AIRCRAFT DETECTED - PortaPack H2")
print("=" * 80)

parser = ADSBParser()
print(f"\nParsing {ADSB_LOG} (last 1000 lines)...")
parser.parse_file(ADSB_LOG, tail_lines=1000)

# Get ALL aircraft (no time filter)
all_aircraft = parser.get_aircraft_list(sort_by='last_seen')

print(f"\n[OK] Found {len(all_aircraft)} aircraft total\n")

# Display all aircraft with detailed info
for i, aircraft in enumerate(all_aircraft, 1):
    print(f"{i:2d}. {aircraft}")

# Detailed view of aircraft with most complete data
print(f"\n" + "=" * 80)
print("DETAILED VIEW (Top 3 with most data):")
print("=" * 80)

# Sort by frames received (most data)
detailed = sorted(all_aircraft, key=lambda ac: ac.frames_received, reverse=True)[:3]

for aircraft in detailed:
    print(f"\nICAO: {aircraft.icao}")
    if aircraft.callsign:
        print(f"  Callsign: {aircraft.callsign}")
    if aircraft.altitude:
        print(f"  Altitude: {aircraft.altitude} feet")
    if aircraft.latitude and aircraft.longitude:
        print(f"  Position: {aircraft.latitude:.6f}, {aircraft.longitude:.6f}")
        # Distance from Brussels (rough estimate)
        brussels_lat, brussels_lon = 50.8503, 4.3517
        lat_diff = abs(aircraft.latitude - brussels_lat)
        lon_diff = abs(aircraft.longitude - brussels_lon)
        distance_km = ((lat_diff ** 2 + lon_diff ** 2) ** 0.5) * 111  # rough km
        print(f"  Distance from Brussels: ~{distance_km:.1f} km")
    if aircraft.speed:
        print(f"  Speed: {aircraft.speed} knots")
    if aircraft.heading:
        print(f"  Heading: {aircraft.heading}°")
    if aircraft.vertical_rate:
        direction = "climbing" if aircraft.vertical_rate > 0 else "descending" if aircraft.vertical_rate < 0 else "level"
        print(f"  Vertical rate: {aircraft.vertical_rate} ft/min ({direction})")
    if aircraft.squawk:
        print(f"  Squawk: {aircraft.squawk}")
    if aircraft.last_seen:
        print(f"  Last seen: {aircraft.last_seen.strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"  Frames received: {aircraft.frames_received}")

print(f"\n" + "=" * 80)
