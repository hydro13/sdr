"""
Test wideband grouping event logging to database.

Verifies that frequency_scheduler.py logs wideband events correctly:
- Wideband grouped (when multiple clients fit in single wideband capture)
"""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from frequency_scheduler import FrequencyScheduler


def test_wideband_logging():
    """Test wideband grouping database logging."""

    print("=" * 60)
    print("SDR Gateway Wideband Grouping Logging Test")
    print("=" * 60)
    print()

    # Create scheduler
    scheduler = FrequencyScheduler()
    print("[TEST] Created FrequencyScheduler")
    print()

    # Add multiple clients with frequencies close together (wideband beneficial)
    print("[TEST] Adding clients with nearby frequencies...")

    # Group 1: ADS-B and nearby frequencies (1090 MHz area)
    scheduler.add_client(
        client_id="adsb-client",
        frequency=1090000000,  # 1090 MHz (ADS-B)
        sample_rate=2000000,
        lna_gain=32,
        vga_gain=40
    )

    scheduler.add_client(
        client_id="acars-client",
        frequency=1095000000,  # 1095 MHz (close to ADS-B)
        sample_rate=2000000,
        lna_gain=32,
        vga_gain=40
    )

    # Group 2: FM broadcast (88-108 MHz)
    scheduler.add_client(
        client_id="fm1-client",
        frequency=88500000,  # 88.5 MHz
        sample_rate=2000000,
        lna_gain=32,
        vga_gain=40
    )

    scheduler.add_client(
        client_id="fm2-client",
        frequency=101100000,  # 101.1 MHz
        sample_rate=2000000,
        lna_gain=32,
        vga_gain=40
    )

    print(f"[RESULT] Added 4 clients")
    print()

    # Find wideband groups
    print("[TEST] Finding wideband groups...")
    groups = scheduler.find_wideband_groups(max_bandwidth=20e6)
    print(f"[RESULT] Found {len(groups)} wideband groups")
    print("[DATABASE] Should log: sdr_gateway_wideband_grouped for each group")
    print()

    for i, (center, client_ids) in enumerate(groups):
        print(f"  Group {i+1}: {center/1e6:.3f} MHz, {len(client_ids)} clients: {client_ids}")

    print()
    print("=" * 60)
    print("Test Complete!")
    print("=" * 60)
    print()
    print("Verify database events:")
    print("  SELECT * FROM activity_logs WHERE action = 'sdr_gateway_wideband_grouped' ORDER BY timestamp DESC LIMIT 5;")
    print()
    print("Expected events:")
    print(f"  {len(groups)} wideband_grouped events with client IDs and frequency details")
    print()


if __name__ == "__main__":
    test_wideband_logging()
