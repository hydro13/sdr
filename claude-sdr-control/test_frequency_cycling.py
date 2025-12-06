#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Frequency Cycling Test - Rapid Switching Between 3 Frequencies

Tests how fast gateway can switch between frequencies using change_frequency.
Goal: 1 second per frequency, cycling through 400 MHz, 700 MHz, 1000 MHz

This gives quasi-parallel monitoring of 3 frequencies!
"""

import asyncio
import websockets
import json
import sys
import io
import time

# Fix Windows encoding
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

async def test_frequency_cycling():
    """Test rapid frequency cycling"""

    frequencies = [
        (400e6, "400 MHz"),
        (700e6, "700 MHz"),
        (1000e6, "1000 MHz"),
    ]

    seconds_per_freq = 1  # 1 second per frequency
    num_cycles = 5  # 5 complete cycles

    uri = "ws://localhost:5053"

    print("=" * 70)
    print("FREQUENCY CYCLING TEST - Rapid Multi-Frequency Monitoring")
    print("=" * 70)
    print()
    print("Frequencies:")
    for freq, name in frequencies:
        print(f"  • {name}")
    print()
    print(f"Cycle time: {seconds_per_freq} second per frequency")
    print(f"Total cycles: {num_cycles}")
    print(f"Total runtime: ~{num_cycles * len(frequencies) * seconds_per_freq} seconds")
    print()
    print("Robin, watch H2 - it should rapidly cycle through all frequencies!")
    print()

    try:
        async with websockets.connect(uri, max_size=20*1024*1024) as ws:
            print("[1] Connected to gateway")

            # Skip welcome
            try:
                await asyncio.wait_for(ws.recv(), timeout=0.5)
            except asyncio.TimeoutError:
                pass

            print()

            # Start stream at first frequency
            print(f"[2] Starting stream @ {frequencies[0][1]}...")
            await ws.send(json.dumps({
                'action': 'start_stream',
                'frequency': frequencies[0][0],
                'sample_rate': 20e6,
                'lna_gain': 16,
                'vga_gain': 20
            }))

            response = json.loads(await ws.recv())

            if response.get('status') != 'ok':
                print(f"    ❌ Failed to start: {response}")
                return False

            print(f"    ✅ Streaming started")
            print()

            # Track statistics
            freq_stats = {name: {'samples': 0, 'bytes': 0, 'switches': 0} for _, name in frequencies}
            current_freq_idx = 0
            switch_times = []

            print(f"[3] Starting frequency cycling ({num_cycles} cycles)...")
            print()

            for cycle in range(num_cycles):
                print(f"Cycle {cycle + 1}/{num_cycles}:")

                for freq_idx in range(len(frequencies)):
                    freq, name = frequencies[freq_idx]

                    # Switch frequency if not already there
                    if freq_idx != current_freq_idx:
                        print(f"  Switching to {name}...", end=" ", flush=True)
                        switch_start = time.time()

                        await ws.send(json.dumps({
                            'action': 'change_frequency',
                            'frequency': freq
                        }))

                        # Wait for confirmation
                        try:
                            async with asyncio.timeout(0.5):
                                while True:
                                    msg = await ws.recv()
                                    if isinstance(msg, str):
                                        change_resp = json.loads(msg)
                                        if change_resp.get('type') == 'status':
                                            switch_time = time.time() - switch_start
                                            switch_times.append(switch_time)
                                            print(f"✅ ({switch_time*1000:.0f}ms)")
                                            freq_stats[name]['switches'] += 1
                                            break
                        except asyncio.TimeoutError:
                            print("⚠️ timeout")

                        current_freq_idx = freq_idx
                    else:
                        print(f"  At {name} (no switch needed)")

                    # Collect samples for 1 second
                    sample_count = 0
                    total_bytes = 0
                    start_time = time.time()

                    try:
                        async with asyncio.timeout(seconds_per_freq):
                            while True:
                                data = await ws.recv()
                                if isinstance(data, bytes):
                                    sample_count += 1
                                    total_bytes += len(data)
                    except asyncio.TimeoutError:
                        pass

                    elapsed = time.time() - start_time

                    freq_stats[name]['samples'] += sample_count
                    freq_stats[name]['bytes'] += total_bytes

                    print(f"    {name}: {sample_count} batches, {total_bytes/(1024*1024):.1f} MB in {elapsed:.2f}s")

                print()

            # Stop stream
            print("[4] Stopping stream...")
            await ws.send(json.dumps({'action': 'stop_stream'}))

            # Drain stop response
            try:
                async with asyncio.timeout(1):
                    while True:
                        msg = await ws.recv()
                        if isinstance(msg, str):
                            break
            except asyncio.TimeoutError:
                pass

            print()
            print("=" * 70)
            print("RESULTS")
            print("=" * 70)
            print()

            for freq, name in frequencies:
                stats = freq_stats[name]
                print(f"{name}:")
                print(f"  Samples: {stats['samples']} batches")
                print(f"  Data: {stats['bytes']/(1024*1024):.1f} MB")
                print(f"  Switches: {stats['switches']} times")
                print()

            if switch_times:
                avg_switch = sum(switch_times) / len(switch_times)
                min_switch = min(switch_times)
                max_switch = max(switch_times)

                print("Switch Performance:")
                print(f"  Average: {avg_switch*1000:.0f} ms")
                print(f"  Fastest: {min_switch*1000:.0f} ms")
                print(f"  Slowest: {max_switch*1000:.0f} ms")
                print()

            # Check if all frequencies got data
            all_got_data = all(stats['samples'] > 0 for stats in freq_stats.values())

            if all_got_data:
                print("✅ SUCCESS: All frequencies received data!")
                print("✅ Rapid frequency cycling works!")
                print()
                print("Gateway can quasi-parallel monitor multiple frequencies!")
                return True
            else:
                print("⚠️ Not all frequencies received data")
                return False

    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == '__main__':
    result = asyncio.run(test_frequency_cycling())
    exit(0 if result else 1)
