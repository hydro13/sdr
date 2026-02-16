#!/usr/bin/env python3
"""
Debug script to see raw PortaPack responses
"""

import os
from src.claude_sdr.controllers.portapack import PortaPackController

# Connect to PortaPack (try 115200 - standard for USB serial)
controller = PortaPackController(port=os.getenv('SDR_PORT', '/dev/ttyACM0'), baudrate=115200, timeout=2.0)

try:
    print("Connecting...")
    controller.connect()
    print("Connected!\n")

    # Test applist command
    print("=" * 60)
    print("Testing 'applist' command:")
    print("=" * 60)
    response = controller.send_command("applist")
    print(f"Raw response:\n{repr(response)}\n")
    print(f"Response length: {len(response)} characters")
    print(f"Lines: {len(response.split(chr(10)))}")
    print("=" * 60)
    print()

    # Test accessibility_readall
    print("=" * 60)
    print("Testing 'accessibility_readall' command:")
    print("=" * 60)
    response2 = controller.send_command("accessibility_readall")
    print(f"Raw response:\n{repr(response2)}\n")
    print(f"Response length: {len(response2)} characters")
    print("=" * 60)

finally:
    controller.disconnect()
    print("\nDisconnected!")
