#!/usr/bin/env python3
"""
Read ADS-B aircraft data - CORRECT VERSION with fseek 0
"""

from src.claude_sdr.controllers.portapack import PortaPackController

controller = PortaPackController(port='COM3', baudrate=115200, timeout=5.0)

try:
    print("Connecting...")
    controller.connect()
    print("Connected!\n")

    print("=" * 80)
    print("Reading ADSB.TXT with correct method...")
    print("=" * 80)

    # Open file
    response = controller.send_command("fopen LOGS/ADSB.TXT r")
    print(f"1. fopen: {response.split(chr(10))[0]}")

    # Seek to beginning!
    response = controller.send_command("fseek 0")
    print(f"2. fseek 0: {response.split(chr(10))[0]}")

    # Read first 2000 bytes
    response = controller.send_command("fread 2000")
    print(f"\n3. File content (first 2000 bytes):\n")
    print(response)

    # Close file
    controller.send_command("fclose")
    print("\n4. File closed")

    print("\n" + "=" * 80)

finally:
    controller.disconnect()
