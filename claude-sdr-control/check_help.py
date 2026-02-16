#!/usr/bin/env python3
"""
Check Serial Console help for ALL available commands
"""

import os
from src.claude_sdr.controllers.portapack import PortaPackController

controller = PortaPackController(port=os.getenv('SDR_PORT', '/dev/ttyACM0'), baudrate=115200, timeout=5.0)

try:
    print("Connecting...")
    controller.connect()
    print("[OK] Connected!\n")

    print("=" * 80)
    print("SERIAL CONSOLE HELP - All Commands")
    print("=" * 80)

    # Get full help
    response = controller.send_command("help")
    print(response)

    print("\n" + "=" * 80)
    print("FILE-RELATED COMMANDS (filtered):")
    print("=" * 80)

    # Filter for file-related commands
    file_commands = []
    for line in response.split('\n'):
        line_lower = line.lower()
        if any(keyword in line_lower for keyword in ['file', 'read', 'write', 'open', 'close', 'seek', 'cat', 'dump', 'log']):
            file_commands.append(line)

    for cmd in file_commands:
        print(cmd)

    if not file_commands:
        print("[INFO] No obvious file commands found in help")
        print("[INFO] Showing all commands:")
        for line in response.split('\n'):
            if line.strip():
                print(f"  {line}")

    print("\n" + "=" * 80)

finally:
    controller.disconnect()
