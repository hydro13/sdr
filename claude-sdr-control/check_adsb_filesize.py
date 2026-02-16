#!/usr/bin/env python3
"""
Check ADS-B log file size
"""

import os
from src.claude_sdr.controllers.portapack import PortaPackController

controller = PortaPackController(port=os.getenv('SDR_PORT', '/dev/ttyACM0'), baudrate=115200, timeout=3.0)

try:
    print("Connecting...")
    controller.connect()
    print("Connected!\n")

    # Check file size
    print("=" * 80)
    print("Checking ADSB.TXT file size...")
    print("=" * 80)

    response = controller.send_command("filesize LOGS/ADSB.TXT")
    print(f"Response: {response}")

    print("\n" + "=" * 80)

finally:
    controller.disconnect()
