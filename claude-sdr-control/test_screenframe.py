#!/usr/bin/env python3
"""
Test screenframe command to get raw screen data
"""

from src.claude_sdr.controllers.portapack import PortaPackController

controller = PortaPackController(port='COM3', baudrate=115200, timeout=3.0)

try:
    print("Connecting...")
    controller.connect()
    print("Connected!\n")

    print("=" * 80)
    print("Testing screenframe command...")
    print("=" * 80)

    response = controller.send_command("screenframe")

    print(f"\nResponse length: {len(response)} bytes")
    print(f"First 500 chars: {response[:500]}")

    # Try to find text patterns (ICAO codes are 6 hex chars)
    import re

    # Look for hex patterns (ICAO codes)
    hex_patterns = re.findall(r'\b[0-9A-F]{6}\b', response)
    if hex_patterns:
        print(f"\nPossible ICAO codes found: {hex_patterns[:10]}")

    # Look for altitude patterns (numbers followed by ft or m)
    altitude_patterns = re.findall(r'\d+(?:ft|m)', response)
    if altitude_patterns:
        print(f"Possible altitudes: {altitude_patterns[:10]}")

    print("\n" + "=" * 80)

finally:
    controller.disconnect()
