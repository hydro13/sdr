#!/usr/bin/env python3
"""
Test reading 'ADSB.TXT r' (with space and r) instead of 'ADSB.TXT'
"""

from src.claude_sdr.controllers.portapack import PortaPackController

controller = PortaPackController(port='COM3', baudrate=115200, timeout=5.0)

try:
    print("Connecting...")
    controller.connect()
    print("Connected!\n")

    print("=" * 80)
    print("Testing: Read 'ADSB.TXT r' (with space and r)")
    print("=" * 80)

    # Try reading the file with "r" in name
    print("\n1. Opening 'LOGS/ADSB.TXT r'...")
    response = controller.send_command("fopen LOGS/ADSB.TXT r")
    print(f"Response: {response}")

    print("\n2. Seeking to position 0...")
    response = controller.send_command("fseek 0")
    print(f"Response: {response}")

    print("\n3. Reading 1000 bytes with frb...")
    response = controller.send_command("frb 1000")
    print(f"Length: {len(response)} chars")
    print(f"Content:\n{response}")

    controller.send_command("fclose")

    print("\n" + "=" * 80)

finally:
    controller.disconnect()
