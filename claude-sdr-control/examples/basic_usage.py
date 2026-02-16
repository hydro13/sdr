"""
Basic usage example for Claude SDR Control

This example shows how to use the library directly from Python.
"""

import os
from src.claude_sdr import UnifiedSDRController, SDRBackend

# Example 1: Simple frequency control
def example_frequency_control():
    """Set frequency on PortaPack"""
    print("Example 1: Frequency Control")
    print("-" * 40)

    # Create controller with context manager (auto connect/disconnect)
    with UnifiedSDRController(
        backend=SDRBackend.PORTAPACK,
        connection_params={'port': os.getenv('SDR_PORT', '/dev/ttyACM0')}  # Configurable via SDR_PORT env var
    ) as sdr:
        # Set frequency to 433.92 MHz
        print("Setting frequency to 433.92 MHz...")
        sdr.set_frequency(433.92e6)

        # Get current status
        status = sdr.get_status()
        print(f"Current frequency: {status.frequency/1e6:.3f} MHz")
        print(f"Current app: {status.current_app}")

    print("✓ Done!\n")


# Example 2: List and start apps
def example_app_management():
    """List available apps and start one"""
    print("Example 2: App Management")
    print("-" * 40)

    with UnifiedSDRController(
        backend=SDRBackend.PORTAPACK,
        connection_params={'port': os.getenv('SDR_PORT', '/dev/ttyACM0')}
    ) as sdr:
        # List all available apps
        print("Available apps:")
        apps = sdr.list_apps()
        for app in apps:
            print(f"  - {app['short_name']:15s} ({app['category']})")

        # Start frequency receiver app
        print("\nStarting rx_freq app...")
        sdr.start_app("rx_freq")

        print("✓ App started!")

    print("✓ Done!\n")


# Example 3: Manual control (without context manager)
def example_manual_control():
    """Manual connection management"""
    print("Example 3: Manual Control")
    print("-" * 40)

    # Create controller
    sdr = UnifiedSDRController(
        backend=SDRBackend.PORTAPACK,
        connection_params={'port': os.getenv('SDR_PORT', '/dev/ttyACM0')}
    )

    try:
        # Connect manually
        print("Connecting...")
        sdr.connect()
        print("✓ Connected!")

        # Do operations
        print("Setting frequency to 433.92 MHz...")
        sdr.set_frequency(433.92e6)

        print("Sending keyboard input...")
        sdr.send_keyboard("433920000")

    except Exception as e:
        print(f"✗ Error: {e}")

    finally:
        # Always disconnect
        print("Disconnecting...")
        sdr.disconnect()
        print("✓ Done!\n")


if __name__ == "__main__":
    print("Claude SDR Control - Basic Usage Examples")
    print("=" * 40)
    print()

    try:
        # Run examples (comment out if no hardware connected)
        # example_frequency_control()
        # example_app_management()
        # example_manual_control()

        print("NOTE: Examples are commented out by default.")
        print("Uncomment the example functions above if you have hardware connected.")

    except Exception as e:
        print(f"Error running examples: {e}")
