#!/usr/bin/env python3
"""Test exit to main menu from any app."""

import asyncio
import websockets
import json


async def exit_to_menu():
    """Exit current app and return to main menu."""
    uri = "ws://localhost:5052/portapack"

    async with websockets.connect(uri) as ws:
        print("\n" + "="*60)
        print("EXIT TO MAIN MENU - Testing")
        print("="*60)

        print("\nSending sequence: UP -> LEFT -> ENTER")

        # UP button
        print("  [1/3] UP...")
        await ws.send(json.dumps({"action": "raw_command", "command": "keyboard UP"}))
        result = json.loads(await ws.recv())
        print(f"        Response: {result['status']}")
        await asyncio.sleep(0.3)

        # LEFT button
        print("  [2/3] LEFT...")
        await ws.send(json.dumps({"action": "raw_command", "command": "keyboard LEFT"}))
        result = json.loads(await ws.recv())
        print(f"        Response: {result['status']}")
        await asyncio.sleep(0.3)

        # ENTER button
        print("  [3/3] ENTER...")
        await ws.send(json.dumps({"action": "raw_command", "command": "keyboard ENTER"}))
        result = json.loads(await ws.recv())
        print(f"        Response: {result['status']}")
        await asyncio.sleep(0.5)

        # Check UI state
        print("\nChecking UI state...")
        await ws.send(json.dumps({"action": "get_ui_state"}))
        ui_result = json.loads(await ws.recv())

        print(f"\nUI Elements found: {ui_result.get('element_count', 0)}")
        if ui_result.get('elements'):
            for elem in ui_result['elements'][:5]:
                print(f"  - {elem['name']}: {elem['value']}")

        print("\n" + "="*60)
        print("DONE - Check H2 screen to confirm main menu")
        print("="*60)


if __name__ == "__main__":
    asyncio.run(exit_to_menu())
