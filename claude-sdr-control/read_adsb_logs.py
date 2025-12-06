#!/usr/bin/env python3
"""
Read ADS-B log files from PortaPack SD card via serial console
"""

from src.claude_sdr.controllers.portapack import PortaPackController

controller = PortaPackController(port='COM3', baudrate=115200, timeout=3.0)

try:
    print("Connecting...")
    controller.connect()
    print("Connected!\n")

    # List files in LOGS directory
    print("=" * 80)
    print("Listing files in LOGS directory...")
    print("=" * 80)
    response = controller.send_command("ls LOGS")
    print(response)
    print()

    # Look for ADSB log files
    for line in response.split('\n'):
        if 'ADSB' in line.upper() or 'adsb' in line:
            print(f"Found ADS-B log: {line}")

    print("\n" + "=" * 80)

finally:
    controller.disconnect()
