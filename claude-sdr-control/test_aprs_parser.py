#!/usr/bin/env python3
"""
Test script for APRS parser

Tests various APRS packet formats to verify parser functionality.
"""

from src.claude_sdr.parsers.aprs import APRSParser, APRSStation

def test_aprs_parser():
    """Test APRS parser with sample packets."""

    parser = APRSParser()

    # Sample APRS packets (various formats)
    test_packets = [
        # Position without timestamp
        "N0CALL>APRS,WIDE1-1:!4903.50N/07201.75W-Test Station",

        # Position with timestamp
        "W1ABC>APRS,WIDE2-1:@092345z5123.45N/00612.34E>Mobile Station",

        # Position with course/speed
        "KE7XYZ>APRS:!3456.78N/11234.56W>270/035/A=001234Car driving west",

        # Weather station
        "WX5ST>APRS:@092345z4903.50N/07201.75W_000/000g000t077r000p000P000h50b09900Weather",

        # Different symbol table (alternate) - correct format: !LAT\LON&
        "PE1XYZ>APRS:!5200.00N\\00430.00E&Home QTH",
    ]

    print("=" * 80)
    print("APRS PARSER TEST")
    print("=" * 80)
    print()

    # Parse all packets
    for i, packet in enumerate(test_packets, 1):
        print(f"Test {i}: {packet}")
        callsign = parser.parse_packet(packet)

        if callsign:
            station = parser.get_station_by_callsign(callsign)
            print(f"  [OK] Parsed: {station}")
            print(f"  Position: {station.latitude:.4f}, {station.longitude:.4f}" if station.latitude else "  No position")
            print(f"  Symbol: {station.symbol_table}{station.symbol_code}" if station.symbol_table else "  No symbol")
            print(f"  Comment: {station.comment}" if station.comment else "  No comment")
            if station.altitude:
                print(f"  Altitude: {station.altitude}m")
            if station.speed:
                print(f"  Speed: {station.speed}km/h")
            if station.heading:
                print(f"  Heading: {station.heading} deg")
        else:
            print(f"  [FAIL] Failed to parse")

        print()

    # Print summary
    print("=" * 80)
    print(f"SUMMARY: {len(parser.stations)} stations tracked")
    print("=" * 80)

    stations_list = parser.get_stations_list(sort_by='callsign')
    for station in stations_list:
        print(f"  {station}")

    print()
    print("[OK] Test complete!")
    print()

    # Test specific lookups
    print("Testing station lookup:")
    test_call = "N0CALL"
    station = parser.get_station_by_callsign(test_call)
    if station:
        print(f"  Found {test_call}: {station}")
        print(f"  Position history: {len(station.position_history)} waypoints")
    else:
        print(f"  Station {test_call} not found")

    return parser

if __name__ == "__main__":
    parser = test_aprs_parser()
