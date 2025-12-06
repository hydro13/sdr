#!/usr/bin/env python3
"""
Test LIVE screen reading from PortaPack (normal mode, not USB)
"""

from src.claude_sdr.controllers.portapack import PortaPackController
import time

controller = PortaPackController(port='COM3', baudrate=115200, timeout=5.0)

try:
    print("Connecting to PortaPack (normal mode)...")
    controller.connect()
    print("[OK] Connected!\n")

    print("=" * 80)
    print("TEST 1: Check which app is running")
    print("=" * 80)

    # Try to read screen via accessibility
    response = controller.send_command("accessibility_readall")
    print(f"Screen elements:\n{response}\n")

    # Check if ADS-B is in response
    if "ADS-B" in response:
        print("[OK] ADS-B app is running!")
    else:
        print("[INFO] ADS-B app might not be running")
        print("[INFO] Starting ADS-B app...")
        controller.send_command("appstart adsbrx")
        time.sleep(2)

        # Read screen again
        response = controller.send_command("accessibility_readall")
        print(f"\nScreen after starting ADS-B:\n{response}\n")

    print("=" * 80)
    print("TEST 2: Try to read file via serial (in normal mode)")
    print("=" * 80)

    # Get file size
    size_response = controller.send_command("filesize LOGS/ADSB.TXT")
    print(f"File size response:\n{size_response}\n")

    # Try opening and reading
    print("Opening file...")
    controller.send_command("fopen LOGS/ADSB.TXT r")

    print("Seeking to end - 500 bytes...")
    # Parse filesize from response
    for line in size_response.split('\n'):
        if line.strip().isdigit():
            filesize = int(line.strip())
            seek_pos = max(0, filesize - 500)
            controller.send_command(f"fseek {seek_pos}")
            break

    print("Reading last 500 bytes with frb...")
    read_response = controller.send_command("frb 500")
    print(f"Read response ({len(read_response)} chars):")
    print(read_response)

    controller.send_command("fclose")

    print("\n" + "=" * 80)

finally:
    controller.disconnect()
