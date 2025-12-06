#!/usr/bin/env python3
"""
Test file reading via serial in NORMAL mode (not USB)
"""

from src.claude_sdr.controllers.portapack import PortaPackController

controller = PortaPackController(port='COM3', baudrate=115200, timeout=5.0)

try:
    print("Connecting...")
    controller.connect()
    print("[OK] Connected!\n")

    print("=" * 80)
    print("Reading ADSB.TXT via serial (device in NORMAL mode)")
    print("=" * 80)

    # Get file size
    print("\n1. Getting file size...")
    response = controller.send_command("filesize LOGS/ADSB.TXT")
    print(f"Response:\n{response}")

    # Extract filesize
    filesize = None
    for line in response.split('\n'):
        if line.strip().isdigit():
            filesize = int(line.strip())
            print(f"[OK] File size: {filesize} bytes")
            break

    if not filesize:
        print("[ERROR] Could not get file size!")
        exit(1)

    # Open file
    print("\n2. Opening file for reading...")
    response = controller.send_command("fopen LOGS/ADSB.TXT r")
    print(f"Response: {response.split(chr(10))[0]}")

    # Seek to near end (last 1000 bytes)
    seek_pos = max(0, filesize - 1000)
    print(f"\n3. Seeking to position {seek_pos} (last 1000 bytes)...")
    response = controller.send_command(f"fseek {seek_pos}")
    print(f"Response: {response.split(chr(10))[0]}")

    # Read with frb (binary read)
    print(f"\n4. Reading 1000 bytes with frb...")
    response = controller.send_command("frb 1000")
    print(f"Response length: {len(response)} chars")
    print(f"\nContent preview (first 500 chars):")
    print(response[:500])
    print(f"\n...Content preview (last 500 chars):")
    print(response[-500:])

    # Close
    controller.send_command("fclose")
    print("\n5. File closed")

    # Analysis
    print("\n" + "=" * 80)
    print("ANALYSIS:")
    if len(response) > 50 and "ICAO:" in response:
        print("[OK] SUCCESS! Got aircraft data via serial!")
        # Count ICAO codes
        icao_count = response.count("ICAO:")
        print(f"[OK] Found {icao_count} ICAO references in data")
    elif len(response) < 20:
        print("[ERROR] No data returned (empty response)")
    else:
        print(f"[?] Got {len(response)} chars, checking format...")
        print(f"    Contains 'ICAO:': {('ICAO:' in response)}")
        print(f"    Contains digits: {any(c.isdigit() for c in response)}")
        print(f"    First 100 chars: {response[:100]}")

    print("=" * 80)

finally:
    controller.disconnect()
