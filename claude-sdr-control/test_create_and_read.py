#!/usr/bin/env python3
"""
Test: Create a small file and try to read it back
"""

from src.claude_sdr.controllers.portapack import PortaPackController

controller = PortaPackController(port='COM3', baudrate=115200, timeout=5.0)

try:
    print("Connecting...")
    controller.connect()
    print("Connected!\n")

    print("=" * 80)
    print("TEST: Write small file and read it back...")
    print("=" * 80)

    # Create/write a test file
    print("\n1. Creating test file...")
    controller.send_command("fopen LOGS/TEST.TXT w")
    controller.send_command("fwrite 48656C6C6F")  # "Hello" in hex
    controller.send_command("fclose")
    print("   Written 'Hello' to TEST.TXT")

    # Read it back
    print("\n2. Reading test file...")
    controller.send_command("fopen LOGS/TEST.TXT r")
    controller.send_command("fseek 0")
    response = controller.send_command("fread 10")
    print(f"   Response: {response}")
    controller.send_command("fclose")

    # Try frb
    print("\n3. Reading with frb...")
    controller.send_command("fopen LOGS/TEST.TXT r")
    controller.send_command("fseek 0")
    response2 = controller.send_command("frb 10")
    print(f"   Response: {response2}")
    controller.send_command("fclose")

    print("\n" + "=" * 80)

finally:
    controller.disconnect()
