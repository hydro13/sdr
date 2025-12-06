#!/usr/bin/env python3
"""
Test ADS-B aircraft parser with LIVE data from PortaPack!
"""

from src.claude_sdr.parsers.adsb import ADSBParser

# Path to PortaPack USB drive (Windows Git Bash format)
ADSB_LOG = "E:/LOGS/ADSB.TXT"

print("=" * 80)
print("LIVE AIRCRAFT TRACKING - Reading from PortaPack H2")
print("=" * 80)

# Parse last 1000 lines (recent aircraft only)
parser = ADSBParser()
print(f"\nParsing {ADSB_LOG} (last 1000 lines)...")
parser.parse_file(ADSB_LOG, tail_lines=1000)

# Get recent aircraft (seen in last 5 minutes)
recent_aircraft = parser.get_aircraft_list(recent_seconds=300, sort_by='last_seen')

print(f"\n[OK] Found {len(recent_aircraft)} aircraft (last 5 minutes)\n")

# Display aircraft
for i, aircraft in enumerate(recent_aircraft, 1):
    print(f"{i:2d}. {aircraft}")

# Show statistics
print(f"\n" + "=" * 80)
print(f"STATISTICS:")
print(f"  Total aircraft in database: {len(parser.aircraft)}")
print(f"  Aircraft with position: {sum(1 for ac in parser.aircraft.values() if ac.latitude)}")
print(f"  Aircraft with callsign: {sum(1 for ac in parser.aircraft.values() if ac.callsign)}")
print(f"  Total frames processed: {sum(ac.frames_received for ac in parser.aircraft.values())}")
print("=" * 80)
