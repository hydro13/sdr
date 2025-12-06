#!/usr/bin/env python3
"""
Test frb (binary read) command for ADS-B log
"""

from src.claude_sdr.controllers.portapack import PortaPackController

controller = PortaPackController(port='COM3', baudrate=115200, timeout=5.0)

try:
    print("Connecting...")
    controller.connect()
    print("Connected!\n")

    print("=" * 80)
    print("Testing frb (binary read) on ADSB.TXT...")
    print("=" * 80)

    # Open file
    response = controller.send_command("fopen LOGS/ADSB.TXT r")
    print(f"1. fopen: OK")

    # Seek to beginning
    response = controller.send_command("fseek 0")
    print(f"2. fseek 0: OK")

    # Try frb (binary read) - read 500 bytes
    print(f"3. Reading with frb (binary)...\n")
    response = controller.send_command("frb 500")

    print(f"Response length: {len(response)} chars")
    print(f"First 200 chars:\n{response[:200]}")
    print(f"\nLast 200 chars:\n{response[-200:]}")

    # Look for readable text patterns
    if any(c.isalpha() for c in response):
        print("\n✓ Contains text characters!")
        # Find lines with ICAO-like patterns
        for line in response.split('\n')[:20]:
            if line.strip():
                print(f"  {line[:80]}")

    # Close file
    controller.send_command("fclose")
    print("\n4. File closed")

    print("\n" + "=" * 80)

finally:
    controller.disconnect()
