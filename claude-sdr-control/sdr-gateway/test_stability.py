"""Long-term stability test for SDR Gateway

Tests:
- Continuous operation for 10+ minutes (configurable)
- Rapid connect/disconnect cycles
- Sample quality monitoring
- Error rate tracking
- Performance metrics

Usage:
    python test_stability.py --duration 600    # 10 minutes
    python test_stability.py --duration 3600   # 1 hour
    python test_stability.py --duration 36000  # 10 hours
"""

import asyncio
import websockets
import json
import numpy as np
import time
import sys
from datetime import datetime, timedelta
import argparse

class StabilityTest:
    def __init__(self, uri='ws://localhost:5053', duration_seconds=600):
        self.uri = uri
        self.duration_seconds = duration_seconds
        self.start_time = None
        self.end_time = None

        # Statistics
        self.total_requests = 0
        self.successful_requests = 0
        self.failed_requests = 0
        self.total_samples_received = 0
        self.total_bytes_received = 0
        self.errors = []
        self.power_readings = []

        # Timing
        self.request_times = []

    async def run(self):
        """Run stability test"""
        print("=" * 70)
        print("SDR Gateway - Long-Term Stability Test")
        print("=" * 70)
        print(f"Duration: {self.duration_seconds} seconds ({self.duration_seconds/60:.1f} minutes)")
        print(f"Target: ws://{self.uri}")
        print(f"Started: {datetime.now()}")
        print("=" * 70)
        print()

        self.start_time = time.time()

        try:
            await self.stability_loop()
        except KeyboardInterrupt:
            print("\n[INTERRUPTED] Test stopped by user (Ctrl+C)")
        except Exception as e:
            print(f"\n[FATAL ERROR] Test crashed: {e}")
            self.errors.append(('FATAL', str(e), time.time()))
        finally:
            self.end_time = time.time()
            self.print_results()

    async def stability_loop(self):
        """Main test loop - continuous requests"""
        request_count = 0

        while (time.time() - self.start_time) < self.duration_seconds:
            request_count += 1
            elapsed = time.time() - self.start_time
            remaining = self.duration_seconds - elapsed

            print(f"\n[Request #{request_count}] Elapsed: {elapsed:.1f}s, Remaining: {remaining:.1f}s")

            try:
                # Connect, request, receive, disconnect
                start_req = time.time()
                await self.single_request()
                req_time = time.time() - start_req

                self.request_times.append(req_time)
                self.successful_requests += 1

                print(f"  [OK] Request time: {req_time:.2f}s")

            except Exception as e:
                self.failed_requests += 1
                self.errors.append(('REQUEST_FAILED', str(e), time.time()))
                print(f"  [ERROR] {e}")

            self.total_requests += 1

            # Progress update every 10 requests
            if request_count % 10 == 0:
                self.print_progress()

            # Small delay to avoid hammering
            await asyncio.sleep(1)

    async def single_request(self):
        """Single request cycle"""
        # Connect
        async with websockets.connect(self.uri, max_size=20*1024*1024) as ws:
            # Skip welcome
            await ws.recv()

            # Request 1090 MHz
            await ws.send(json.dumps({
                'action': 'request_frequency',
                'frequency': 1090e6,
                'sample_rate': 2e6,
                'lna_gain': 32,
                'vga_gain': 40
            }))

            # Get status
            status = await ws.recv()
            status_data = json.loads(status)

            if status_data.get('type') == 'error':
                raise Exception(f"Gateway error: {status_data.get('message')}")

            # Get samples
            samples_bytes = await ws.recv()

            if not isinstance(samples_bytes, bytes):
                raise Exception(f"Expected binary samples, got {type(samples_bytes)}")

            # Analyze samples
            samples_raw = np.frombuffer(samples_bytes, dtype=np.int8)
            i = samples_raw[::2]
            q = samples_raw[1::2]
            iq = (i + 1j * q).astype(np.complex64) / 128.0

            # Power
            power = np.abs(iq)**2
            avg_power_dbm = 10 * np.log10(np.mean(power) + 1e-10)

            # Statistics
            self.total_samples_received += len(iq)
            self.total_bytes_received += len(samples_bytes)
            self.power_readings.append(avg_power_dbm)

            print(f"    Samples: {len(iq):,} IQ pairs, Power: {avg_power_dbm:.1f} dBm")

    def print_progress(self):
        """Print progress update"""
        elapsed = time.time() - self.start_time
        success_rate = (self.successful_requests / self.total_requests * 100) if self.total_requests > 0 else 0

        print()
        print("  " + "-" * 66)
        print(f"  Progress: {elapsed:.0f}s / {self.duration_seconds}s ({elapsed/self.duration_seconds*100:.1f}%)")
        print(f"  Requests: {self.total_requests} total, {self.successful_requests} OK, {self.failed_requests} failed")
        print(f"  Success rate: {success_rate:.1f}%")
        print(f"  Samples: {self.total_samples_received:,} IQ pairs ({self.total_bytes_received/1024/1024:.1f} MB)")
        if self.request_times:
            print(f"  Avg request time: {np.mean(self.request_times):.2f}s (min: {min(self.request_times):.2f}s, max: {max(self.request_times):.2f}s)")
        print("  " + "-" * 66)
        print()

    def print_results(self):
        """Print final test results"""
        actual_duration = self.end_time - self.start_time if self.end_time else 0

        print("\n" + "=" * 70)
        print("STABILITY TEST RESULTS")
        print("=" * 70)
        print()

        print(f"Duration:")
        print(f"  Target: {self.duration_seconds}s ({self.duration_seconds/60:.1f} min)")
        print(f"  Actual: {actual_duration:.1f}s ({actual_duration/60:.1f} min)")
        print()

        print(f"Requests:")
        print(f"  Total: {self.total_requests}")
        print(f"  Successful: {self.successful_requests}")
        print(f"  Failed: {self.failed_requests}")
        if self.total_requests > 0:
            print(f"  Success rate: {self.successful_requests/self.total_requests*100:.2f}%")
        print()

        print(f"Data:")
        print(f"  Total samples: {self.total_samples_received:,} IQ pairs")
        print(f"  Total bytes: {self.total_bytes_received:,} ({self.total_bytes_received/1024/1024:.1f} MB)")
        if actual_duration > 0:
            print(f"  Throughput: {self.total_bytes_received/actual_duration/1024:.1f} KB/s")
        print()

        if self.request_times:
            print(f"Request Times:")
            print(f"  Average: {np.mean(self.request_times):.3f}s")
            print(f"  Minimum: {min(self.request_times):.3f}s")
            print(f"  Maximum: {max(self.request_times):.3f}s")
            print(f"  Std dev: {np.std(self.request_times):.3f}s")
            print()

        if self.power_readings:
            print(f"Power Readings:")
            print(f"  Average: {np.mean(self.power_readings):.1f} dBm")
            print(f"  Minimum: {min(self.power_readings):.1f} dBm")
            print(f"  Maximum: {max(self.power_readings):.1f} dBm")
            print(f"  Std dev: {np.std(self.power_readings):.1f} dBm")
            print()

        if self.errors:
            print(f"Errors ({len(self.errors)} total):")
            for error_type, error_msg, error_time in self.errors[-10:]:  # Last 10
                elapsed = error_time - self.start_time
                print(f"  [{elapsed:.1f}s] {error_type}: {error_msg}")
            if len(self.errors) > 10:
                print(f"  ... and {len(self.errors) - 10} more errors")
            print()

        # Verdict
        print("VERDICT:")
        if self.failed_requests == 0 and actual_duration >= self.duration_seconds:
            print(f"  [SUCCESS] Gateway stable for {actual_duration/60:.1f} minutes!")
            print(f"  {self.total_requests} requests, 0 failures, 100% success rate")
        elif self.failed_requests == 0:
            print(f"  [INTERRUPTED] Gateway stable for {actual_duration/60:.1f} minutes (target: {self.duration_seconds/60:.1f})")
            print(f"  {self.total_requests} requests, 0 failures, 100% success rate")
        else:
            print(f"  [ISSUES] {self.failed_requests} failures out of {self.total_requests} requests")
            print(f"  Success rate: {self.successful_requests/self.total_requests*100:.1f}%")

        print("=" * 70)


async def main():
    parser = argparse.ArgumentParser(description='SDR Gateway Long-Term Stability Test')
    parser.add_argument('--duration', type=int, default=600,
                        help='Test duration in seconds (default: 600 = 10 minutes)')
    parser.add_argument('--uri', type=str, default='ws://localhost:5053',
                        help='Gateway WebSocket URI (default: ws://localhost:5053)')

    args = parser.parse_args()

    test = StabilityTest(uri=args.uri, duration_seconds=args.duration)
    await test.run()


if __name__ == '__main__':
    asyncio.run(main())
