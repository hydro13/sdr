#!/usr/bin/env python3
"""
Read ADS-B aircraft data from ADSB.TXT log file
"""

from src.claude_sdr.controllers.portapack import PortaPackController

controller = PortaPackController(port='COM3', baudrate=115200, timeout=5.0)

try:
    print("Connecting...")
    controller.connect()
    print("Connected!\n")

    # Read ADSB.TXT file
    print("=" * 80)
    print("Reading ADSB.TXT...")
    print("=" * 80)

    # Try to read the file (using fread command)
    response = controller.send_command("fopen LOGS/ADSB.TXT r")
    print(f"fopen response: {response}\n")

    # Read file content
    response = controller.send_command("fread 2000")  # Read 2000 bytes
    print("File content:")
    print(response)

    # Close file
    controller.send_command("fclose")

    print("\n" + "=" * 80)

finally:
    controller.disconnect()
