#!/usr/bin/env python3
"""
Read LAST 1000 bytes of ADS-B log (recent aircraft)
"""

from src.claude_sdr.controllers.portapack import PortaPackController

controller = PortaPackController(port='COM3', baudrate=115200, timeout=5.0)

try:
    print("Connecting...")
    controller.connect()
    print("Connected!\n")

    print("=" * 80)
    print("Reading TAIL of ADSB.TXT (most recent data)...")
    print("=" * 80)

    # Get filesize first
    response = controller.send_command("filesize LOGS/ADSB.TXT")
    lines = response.split('\n')
    filesize = None
    for line in lines:
        if line.strip().isdigit():
            filesize = int(line.strip())
            break

    print(f"File size: {filesize} bytes")

    if filesize:
        # Open file
        controller.send_command("fopen LOGS/ADSB.TXT r")
        print("File opened")

        # Seek to near end (last 1000 bytes)
        seek_pos = max(0, filesize - 1000)
        controller.send_command(f"fseek {seek_pos}")
        print(f"Seeked to position {seek_pos}")

        # Read
        print("\nReading last 1000 bytes with frb...")
        response = controller.send_command("frb 1000")

        print(f"\nResponse length: {len(response)} chars")
        print(f"Content:\n{response}")

        # Close
        controller.send_command("fclose")

    print("\n" + "=" * 80)

finally:
    controller.disconnect()
