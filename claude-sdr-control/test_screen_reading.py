#!/usr/bin/env python3
"""
Test screen reading while ADS-B is running
"""

from src.claude_sdr.controllers.portapack import PortaPackController
import time

controller = PortaPackController(port='COM3', baudrate=115200, timeout=2.0)

try:
    print("Connecting...")
    controller.connect()
    print("Connected!\n")

    print("=" * 80)
    print("Reading ADS-B screen (accessibility_readall)...")
    print("=" * 80)

    # Read screen multiple times to see aircraft data
    for i in range(3):
        print(f"\n--- Reading {i+1} ---")
        response = controller.send_command("accessibility_readall")

        # Parse widgets
        for line in response.split('\n'):
            line = line.strip()
            if line and not line.startswith('accessibility_readall') and line not in ['ok', 'ch>']:
                print(line)

        if i < 2:
            print("\nWaiting 2 seconds for more aircraft...")
            time.sleep(2)

    print("\n" + "=" * 80)
    print("Done!")
    print("=" * 80)

finally:
    controller.disconnect()
