#!/usr/bin/env python3
"""
TEST: Keyboard navigation and gain control exploration

Goal: Discover how to navigate the ADS-B app UI and control gains via keyboard command.

From source code analysis (ui_adsb_rx.hpp):
- LNAGainField field_lna
- VGAGainField field_vga
- RFAmpField field_rf_amp

We need to find the keyboard codes for:
- Tab (field navigation)
- Arrow keys (value adjustment)
- Enter (confirmation)
"""

from src.claude_sdr.controllers.portapack import PortaPackController
import time

controller = PortaPackController(port='COM3', baudrate=115200, timeout=5.0)

try:
    print("=" * 80)
    print("KEYBOARD NAVIGATION TEST")
    print("=" * 80)

    print("\nConnecting...")
    controller.connect()
    print("[OK] Connected!\n")

    # Make sure ADS-B app is running
    print("Starting ADS-B app...")
    controller.start_app('adsbrx')
    time.sleep(2)
    print("[OK] ADS-B app started\n")

    # Read current screen state before changes
    print("Reading initial screen state...")
    widgets = controller.read_widgets()
    print(f"[OK] Found {len(widgets)} widgets\n")

    if widgets:
        print("Current UI state:")
        for i, widget in enumerate(widgets, 1):
            focused = " [FOCUSED]" if widget['focused'] else ""
            print(f"  {i}. {widget['type']}: {widget['content']}{focused}")

    print("\n" + "=" * 80)
    print("KEYBOARD CODE DISCOVERY")
    print("=" * 80)

    # Common keyboard codes to test:
    test_keys = {
        'Tab': '09',           # ASCII 9
        'Enter': '0d',         # ASCII 13
        'Escape': '1b',        # ASCII 27
        'Up Arrow': '26',      # Windows VK_UP
        'Down Arrow': '28',    # Windows VK_DOWN
        'Left Arrow': '25',    # Windows VK_LEFT
        'Right Arrow': '27',   # Windows VK_RIGHT
        'Plus': '2b',          # ASCII 43
        'Minus': '2d',         # ASCII 45
    }

    print("\nTesting key codes:")
    print("(Watch the PortaPack screen for changes)\n")

    for key_name, key_code in test_keys.items():
        print(f"Sending: {key_name} (0x{key_code})")
        response = controller.send_command(f"keyboard {key_code}")

        # Read screen after key press
        time.sleep(0.5)
        widgets_after = controller.read_widgets()

        # Check if anything changed
        if widgets_after != widgets:
            print(f"  [OK] Screen changed! New state:")
            for widget in widgets_after:
                focused = " [FOCUSED]" if widget['focused'] else ""
                print(f"    {widget['type']}: {widget['content']}{focused}")
            widgets = widgets_after  # Update baseline
        else:
            print(f"  [INFO] No visible change")

        time.sleep(0.5)

    print("\n" + "=" * 80)
    print("GAIN CONTROL ATTEMPT")
    print("=" * 80)

    # Try to increase LNA gain
    print("\nAttempting to increase LNA gain:")
    print("1. Send Tab to navigate to LNA field")
    controller.send_command("keyboard 09")
    time.sleep(0.5)

    print("2. Send Up Arrow to increase value")
    controller.send_command("keyboard 26")
    time.sleep(0.5)

    print("3. Read screen state")
    widgets_final = controller.read_widgets()
    if widgets_final:
        print("Final state:")
        for widget in widgets_final:
            focused = " [FOCUSED]" if widget['focused'] else ""
            print(f"  {widget['type']}: {widget['content']}{focused}")

    print("\n" + "=" * 80)
    print("TEST COMPLETE")
    print("=" * 80)
    print("\nNext: Based on results, implement gain control methods in PortaPack controller")

finally:
    controller.disconnect()
    print("\nDisconnected from PortaPack")
