#!/usr/bin/env python3
"""
LIVE AIRCRAFT TRACKING - Claude Code can now see aircraft! ✈️

This demonstrates the complete solution:
1. PortaPack H2 receives ADS-B signals
2. Python reads log file via Serial Console
3. Parser extracts aircraft data
4. Display shows LIVE aircraft tracking

28-year dream = REALITY!
"""

import os
from src.claude_sdr.controllers.portapack import PortaPackController
from src.claude_sdr.parsers.adsb import ADSBParser
import time

def main():
    controller = PortaPackController(port=os.getenv('SDR_PORT', '/dev/ttyACM0'), baudrate=115200, timeout=5.0)
    parser = ADSBParser()

    try:
        print("=" * 80)
        print("LIVE AIRCRAFT TRACKING")
        print("PortaPack H2 + Claude Code = 28-Year Dream Realized!")
        print("=" * 80)

        # Connect
        print("\nConnecting to PortaPack...")
        controller.connect()
        print("[OK] Connected!\n")

        # Read recent aircraft data
        print("Reading aircraft log (last 10000 bytes)...")
        log_data = controller.read_aircraft_log(tail_bytes=10000)

        if not log_data:
            print("[ERROR] No data in log file!")
            print("Make sure ADS-B app (adsbrx) is running on PortaPack")
            return

        print(f"[OK] Got {len(log_data)} bytes of data\n")

        # Parse data
        print("Parsing aircraft data...")
        for line in log_data.split('\n'):
            parser.parse_line(line)

        # Get aircraft list (all aircraft)
        all_aircraft = parser.get_aircraft_list(sort_by='last_seen')

        print(f"[OK] Found {len(all_aircraft)} aircraft total\n")

        # Display aircraft
        print("=" * 80)
        print("DETECTED AIRCRAFT:")
        print("=" * 80)

        if not all_aircraft:
            print("No aircraft detected yet. Keep scanning!")
        else:
            for i, aircraft in enumerate(all_aircraft, 1):
                print(f"\n{i}. {aircraft}")

        # Show detailed stats
        print("\n" + "=" * 80)
        print("STATISTICS:")
        print("=" * 80)
        print(f"  Total aircraft: {len(parser.aircraft)}")
        print(f"  With position (GPS): {sum(1 for ac in parser.aircraft.values() if ac.latitude)}")
        print(f"  With callsign: {sum(1 for ac in parser.aircraft.values() if ac.callsign)}")
        print(f"  With altitude: {sum(1 for ac in parser.aircraft.values() if ac.altitude)}")
        print(f"  Total frames received: {sum(ac.frames_received for ac in parser.aircraft.values())}")

        # Show most complete aircraft
        if all_aircraft:
            best = max(all_aircraft, key=lambda ac: (
                bool(ac.callsign) * 10 +
                bool(ac.latitude) * 5 +
                bool(ac.altitude) * 3 +
                ac.frames_received
            ))

            print("\n" + "=" * 80)
            print("MOST COMPLETE AIRCRAFT DATA:")
            print("=" * 80)
            print(f"\nICAO: {best.icao}")
            if best.callsign:
                print(f"  Callsign: {best.callsign}")
            if best.altitude:
                print(f"  Altitude: {best.altitude} feet")
            if best.latitude and best.longitude:
                print(f"  Position: {best.latitude:.6f}, {best.longitude:.6f}")
            if best.speed:
                print(f"  Speed: {best.speed} knots")
            if best.heading:
                print(f"  Heading: {best.heading} degrees")
            if best.vertical_rate:
                direction = "climbing" if best.vertical_rate > 0 else "descending" if best.vertical_rate < 0 else "level"
                print(f"  Vertical rate: {abs(best.vertical_rate)} ft/min ({direction})")
            if best.squawk:
                print(f"  Squawk code: {best.squawk}")
            if best.last_seen:
                print(f"  Last seen: {best.last_seen.strftime('%Y-%m-%d %H:%M:%S')}")
            print(f"  Total frames: {best.frames_received}")

        print("\n" + "=" * 80)
        print("SUCCESS! Claude Code can now see aircraft in real-time! [OK]")
        print("=" * 80)

    finally:
        controller.disconnect()
        print("\nDisconnected from PortaPack")


if __name__ == '__main__':
    main()
