#!/usr/bin/env python3
"""
TEST: Open ADSB.TXT (WITHOUT 'r' parameter!)
"""

from src.claude_sdr.controllers.portapack import PortaPackController

controller = PortaPackController(port='COM3', baudrate=115200, timeout=5.0)

try:
    print("Connecting...")
    controller.connect()
    print("[OK] Connected!\n")

    print("=" * 80)
    print("TEST: Read ADSB.TXT (NOT 'ADSB.TXT r'!)")
    print("=" * 80)

    # Get file size FIRST
    print("\n1. File size check:")
    response = controller.send_command("filesize LOGS/ADSB.TXT")
    print(f"   {response.split(chr(10))[1]} bytes")

    # Open WITHOUT 'r' parameter!
    print("\n2. Opening file (NO MODE PARAMETER)...")
    response = controller.send_command("fopen LOGS/ADSB.TXT")
    print(f"   Response: {response.split(chr(10))[0]}")

    # Seek to beginning
    print("\n3. Seeking to start...")
    controller.send_command("fseek 0")

    # Read first 1000 bytes
    print("\n4. Reading first 1000 bytes with frb...")
    response = controller.send_command("frb 1000")

    print(f"\n   Response length: {len(response)} chars")

    if len(response) > 100:
        print(f"\n   FIRST 500 chars:")
        print(response[:500])
        print(f"\n   LAST 500 chars:")
        print(response[-500:])

        if "ICAO:" in response:
            print("\n   [OK] SUCCESS! Found ICAO codes!")
    else:
        print(f"\n   [ERROR] Still empty: {response}")

    # Close
    controller.send_command("fclose")
    print("\n5. File closed")

    print("\n" + "=" * 80)

finally:
    controller.disconnect()
