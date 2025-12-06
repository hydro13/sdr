"""
Multi-Client Test for SDR Gateway

Tests Phase 2 multi-client functionality:
- Multiple concurrent clients
- Different frequencies per client
- ClientManager tracking
- FrequencyScheduler queue management
- Statistics aggregation

Usage:
    python test_multi_client.py
    python test_multi_client.py --clients 5
    python test_multi_client.py --duration 30
"""

import asyncio
import websockets
import json
import numpy as np
import argparse
from datetime import datetime


class TestClient:
    """Represents a single test client"""

    def __init__(self, client_num: int, frequency: float, uri='ws://localhost:5053'):
        self.client_num = client_num
        self.frequency = frequency
        self.uri = uri
        self.client_id = None

        # Statistics
        self.requests_sent = 0
        self.samples_received = 0
        self.bytes_received = 0
        self.errors = 0

    async def run(self, duration_seconds: int):
        """
        Run client for specified duration

        Args:
            duration_seconds: How long to run
        """
        print(f"[Client {self.client_num}] Starting (freq: {self.frequency/1e6:.3f} MHz)")

        try:
            async with websockets.connect(self.uri, max_size=20*1024*1024) as ws:
                # Receive welcome message
                welcome = await ws.recv()
                welcome_data = json.loads(welcome)
                self.client_id = welcome_data.get('client_id')

                print(f"[Client {self.client_num}] Connected! Gateway assigned ID: {self.client_id}")
                print(f"[Client {self.client_num}] Phase: {welcome_data.get('phase')}, Time slice: {welcome_data.get('time_slice')}s")

                # Run for duration
                start_time = asyncio.get_event_loop().time()

                while (asyncio.get_event_loop().time() - start_time) < duration_seconds:
                    try:
                        # Request frequency
                        await ws.send(json.dumps({
                            'action': 'request_frequency',
                            'frequency': self.frequency,
                            'sample_rate': 2e6,
                            'lna_gain': 32,
                            'vga_gain': 40
                        }))

                        self.requests_sent += 1

                        # Get status
                        status = await ws.recv()
                        status_data = json.loads(status)

                        if status_data.get('type') == 'error':
                            self.errors += 1
                            print(f"[Client {self.client_num}] ERROR: {status_data.get('message')}")
                            continue

                        # Get samples
                        samples_bytes = await ws.recv()

                        if isinstance(samples_bytes, bytes):
                            # Parse IQ samples
                            samples_raw = np.frombuffer(samples_bytes, dtype=np.int8)
                            i = samples_raw[::2]
                            q = samples_raw[1::2]
                            iq = (i + 1j * q).astype(np.complex64) / 128.0

                            # Update statistics
                            self.samples_received += len(iq)
                            self.bytes_received += len(samples_bytes)

                            # Calculate power
                            power = np.abs(iq)**2
                            avg_power_dbm = 10 * np.log10(np.mean(power) + 1e-10)

                            print(f"[Client {self.client_num}] Received {len(iq):,} samples, Power: {avg_power_dbm:.1f} dBm")
                        else:
                            self.errors += 1
                            print(f"[Client {self.client_num}] ERROR: Expected binary data, got {type(samples_bytes)}")

                        # Small delay between requests
                        await asyncio.sleep(1.5)

                    except websockets.ConnectionClosed:
                        print(f"[Client {self.client_num}] Connection closed by server")
                        break
                    except Exception as e:
                        self.errors += 1
                        print(f"[Client {self.client_num}] Request error: {e}")
                        await asyncio.sleep(1)

                print(f"[Client {self.client_num}] Finished (duration reached)")

        except Exception as e:
            print(f"[Client {self.client_num}] Fatal error: {e}")

    def get_stats(self):
        """Get client statistics"""
        return {
            'client_num': self.client_num,
            'client_id': self.client_id,
            'frequency': self.frequency,
            'requests_sent': self.requests_sent,
            'samples_received': self.samples_received,
            'bytes_received': self.bytes_received,
            'errors': self.errors
        }


async def run_multi_client_test(num_clients: int = 3, duration: int = 20):
    """
    Run multi-client test

    Args:
        num_clients: Number of concurrent clients (default: 3)
        duration: Test duration in seconds (default: 20)
    """
    print("=" * 70)
    print("SDR Gateway - Multi-Client Test (Phase 2)")
    print("=" * 70)
    print(f"Clients: {num_clients}")
    print(f"Duration: {duration} seconds")
    print(f"Started: {datetime.now()}")
    print("=" * 70)
    print()

    # Define test frequencies (different for each client)
    frequencies = [
        1090e6,  # ADS-B (aviation)
        162.0e6,  # AIS (marine)
        144.8e6,  # APRS (amateur radio)
        433.92e6,  # ISM band
        915e6,  # ISM band (US)
        2.4e9,  # WiFi
        868e6,  # ISM band (EU)
        137.5e6,  # NOAA weather satellites
    ]

    # Create clients
    clients = []
    for i in range(num_clients):
        freq = frequencies[i % len(frequencies)]
        client = TestClient(client_num=i+1, frequency=freq)
        clients.append(client)

    # Run all clients concurrently
    print(f"Launching {num_clients} concurrent clients...")
    print()

    tasks = [client.run(duration) for client in clients]
    await asyncio.gather(*tasks, return_exceptions=True)

    # Print results
    print()
    print("=" * 70)
    print("MULTI-CLIENT TEST RESULTS")
    print("=" * 70)
    print()

    total_requests = 0
    total_samples = 0
    total_bytes = 0
    total_errors = 0

    for client in clients:
        stats = client.get_stats()

        print(f"Client {stats['client_num']} (ID: {stats['client_id']}, Freq: {stats['frequency']/1e6:.3f} MHz):")
        print(f"  Requests: {stats['requests_sent']}")
        print(f"  Samples: {stats['samples_received']:,}")
        print(f"  Bytes: {stats['bytes_received']:,} ({stats['bytes_received']/1024/1024:.1f} MB)")
        print(f"  Errors: {stats['errors']}")
        print()

        total_requests += stats['requests_sent']
        total_samples += stats['samples_received']
        total_bytes += stats['bytes_received']
        total_errors += stats['errors']

    print("TOTALS:")
    print(f"  Total requests: {total_requests}")
    print(f"  Total samples: {total_samples:,}")
    print(f"  Total bytes: {total_bytes:,} ({total_bytes/1024/1024:.1f} MB)")
    print(f"  Total errors: {total_errors}")
    print()

    # Verdict
    if total_errors == 0 and total_requests > 0:
        print("VERDICT: [PASS] All clients successfully communicated with gateway!")
    elif total_errors < total_requests * 0.1:  # Less than 10% errors
        print(f"VERDICT: [PARTIAL PASS] {total_errors} errors out of {total_requests} requests ({total_errors/total_requests*100:.1f}%)")
    else:
        print(f"VERDICT: [FAIL] {total_errors} errors out of {total_requests} requests ({total_errors/total_requests*100:.1f}%)")

    print("=" * 70)


async def main():
    parser = argparse.ArgumentParser(description='SDR Gateway Multi-Client Test (Phase 2)')
    parser.add_argument('--clients', type=int, default=3,
                        help='Number of concurrent clients (default: 3)')
    parser.add_argument('--duration', type=int, default=20,
                        help='Test duration in seconds (default: 20)')

    args = parser.parse_args()

    await run_multi_client_test(num_clients=args.clients, duration=args.duration)


if __name__ == '__main__':
    asyncio.run(main())
