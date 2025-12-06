"""
Simple SDR Gateway Client

Purpose: Test WebSocket connection to SDR Gateway
Usage: python examples/simple_client.py

Requirements:
    - SDR Gateway running (python src/gateway_service.py)
    - pip install websockets
"""

import asyncio
import websockets
import json
import numpy as np
from datetime import datetime


class SDRClient:
    """Simple client for testing SDR Gateway"""

    def __init__(self, uri='ws://localhost:5053'):
        """
        Initialize client

        Args:
            uri: WebSocket URI (default: ws://localhost:5053)
        """
        self.uri = uri
        self.websocket = None

    async def connect(self):
        """Connect to SDR Gateway"""
        print(f"Connecting to {self.uri}...")
        self.websocket = await websockets.connect(self.uri)
        print("[OK] Connected!")

        # Receive welcome message
        welcome = await self.websocket.recv()
        data = json.loads(welcome)
        print(f"\nWelcome message:")
        print(f"  Type: {data.get('type')}")
        print(f"  Message: {data.get('message')}")
        print(f"  Server time: {data.get('server_time')}")
        print(f"  Phase: {data.get('phase')}")
        print()

    async def request_frequency(self, frequency, sample_rate=2_000_000, lna_gain=32, vga_gain=40):
        """
        Request frequency tuning

        Args:
            frequency: Frequency in Hz (e.g., 1090e6 for 1090 MHz)
            sample_rate: Sample rate in Hz (default: 2 MHz)
            lna_gain: LNA gain in dB (default: 32)
            vga_gain: VGA gain in dB (default: 40)
        """
        print(f"Requesting frequency: {frequency/1e6:.3f} MHz")
        print(f"  Sample rate: {sample_rate/1e6} MSPS")
        print(f"  LNA gain: {lna_gain} dB")
        print(f"  VGA gain: {vga_gain} dB")

        # Send request
        command = {
            'action': 'request_frequency',
            'frequency': frequency,
            'sample_rate': sample_rate,
            'lna_gain': lna_gain,
            'vga_gain': vga_gain
        }
        await self.websocket.send(json.dumps(command))
        print("[OK] Request sent")

        # Wait for status response
        response = await self.websocket.recv()

        # First response should be status
        if isinstance(response, str):
            data = json.loads(response)
            print(f"\n[STATUS] Server response:")
            print(f"  Type: {data.get('type')}")
            print(f"  Status: {data.get('status')}")
            print(f"  Message: {data.get('message')}")

            if data.get('type') == 'error':
                print(f"  [ERROR] Error code: {data.get('error_code')}")
                return

            # Now wait for binary samples
            response = await self.websocket.recv()

        # Check if binary (IQ samples)
        if isinstance(response, bytes):
            print(f"\n[DATA] Received BINARY data (IQ samples): {len(response)} bytes")
            await self.analyze_samples(response)

    async def analyze_samples(self, samples_bytes):
        """
        Analyze IQ samples

        Args:
            samples_bytes: Raw bytes from gateway
        """
        # Parse IQ samples (int8 format: I, Q, I, Q, ...)
        samples_raw = np.frombuffer(samples_bytes, dtype=np.int8)
        i = samples_raw[::2]  # Even indices (I)
        q = samples_raw[1::2]  # Odd indices (Q)

        # Convert to complex
        iq = (i + 1j * q).astype(np.complex64)

        # Normalize (-128...127 → -1...1)
        iq = iq / 128.0

        # Compute statistics
        power = np.abs(iq)**2
        avg_power = np.mean(power)
        avg_power_dbm = 10 * np.log10(avg_power + 1e-10)  # Avoid log(0)

        print(f"\n[STATS] Sample Statistics:")
        print(f"  Total samples: {len(iq)}")
        print(f"  I range: {i.min()} to {i.max()}")
        print(f"  Q range: {q.min()} to {q.max()}")
        print(f"  Average power: {avg_power_dbm:.1f} dBm")
        print(f"  Peak power: {10 * np.log10(np.max(power)):.1f} dBm")

    async def get_status(self):
        """Get gateway status"""
        print("Requesting status...")

        command = {'action': 'get_status'}
        await self.websocket.send(json.dumps(command))

        response = await self.websocket.recv()
        data = json.loads(response)

        print(f"\n[STATUS] Gateway Status:")
        print(f"  Uptime: {data['gateway']['uptime_seconds']:.1f} seconds")
        print(f"  Clients connected: {data['gateway']['clients_connected']}")
        print(f"  Total clients served: {data['gateway']['total_clients_served']}")
        print(f"  Total samples sent: {data['gateway']['total_samples_sent']}")
        print(f"\n  HackRF connected: {data['hackrf']['connected']}")
        if data['hackrf']['connected']:
            print(f"  HackRF serial: {data['hackrf']['serial']}")
            print(f"  Current frequency: {data['hackrf']['current_frequency']}")

    async def stop(self):
        """Stop receiving"""
        print("Sending stop command...")

        command = {'action': 'stop'}
        await self.websocket.send(json.dumps(command))

        response = await self.websocket.recv()
        data = json.loads(response)

        print(f"[OK] {data.get('message')}")

    async def disconnect(self):
        """Disconnect from gateway"""
        if self.websocket:
            await self.websocket.close()
            print("\n[OK] Disconnected")


async def main():
    """Main test flow"""
    print("=" * 60)
    print("SDR Gateway - Simple Test Client")
    print("=" * 60)
    print()

    client = SDRClient()

    try:
        # Connect
        await client.connect()

        # Test 1: Request ADS-B frequency (1090 MHz)
        print("\n" + "=" * 60)
        print("TEST 1: Request ADS-B frequency (1090 MHz)")
        print("=" * 60)
        await client.request_frequency(
            frequency=1090e6,     # 1090 MHz
            sample_rate=2e6,      # 2 MHz
            lna_gain=32,
            vga_gain=40
        )
        await asyncio.sleep(1)

        # Test 2: Get status
        print("\n" + "=" * 60)
        print("TEST 2: Get gateway status")
        print("=" * 60)
        await client.get_status()
        await asyncio.sleep(1)

        # Test 3: Stop
        print("\n" + "=" * 60)
        print("TEST 3: Stop receiving")
        print("=" * 60)
        await client.stop()
        await asyncio.sleep(1)

        # Test 4: Try another frequency (162 MHz - AIS)
        print("\n" + "=" * 60)
        print("TEST 4: Request AIS frequency (162 MHz)")
        print("=" * 60)
        await client.request_frequency(
            frequency=162e6,      # 162 MHz
            sample_rate=2e6,
            lna_gain=32,
            vga_gain=40
        )

    except websockets.ConnectionClosed:
        print("\n[ERROR] Connection closed by server")
    except Exception as e:
        print(f"\n[ERROR] Error: {e}")
    finally:
        await client.disconnect()

    print("\n" + "=" * 60)
    print("Tests complete!")
    print("=" * 60)


if __name__ == '__main__':
    asyncio.run(main())
