"""Quick test of LIVE HackRF streaming"""
import asyncio
import websockets
import json
import numpy as np

async def test_live():
    uri = "ws://localhost:5053"

    # Increase max_size to 20 MB for large IQ samples
    async with websockets.connect(uri, max_size=20*1024*1024) as ws:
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
        print("Status:", json.loads(status)['message'])

        # Get samples
        samples_bytes = await ws.recv()
        print(f"\n[SUCCESS] RECEIVED {len(samples_bytes)} bytes of LIVE IQ samples!")

        # Parse
        samples_raw = np.frombuffer(samples_bytes, dtype=np.int8)
        i = samples_raw[::2]
        q = samples_raw[1::2]
        iq = (i + 1j * q).astype(np.complex64) / 128.0

        # Stats
        power = np.abs(iq)**2
        avg_power_dbm = 10 * np.log10(np.mean(power) + 1e-10)

        print(f"  Samples: {len(iq):,} IQ pairs")
        print(f"  I range: {i.min()} to {i.max()}")
        print(f"  Q range: {q.min()} to {q.max()}")
        print(f"  Avg power: {avg_power_dbm:.1f} dBm")
        print("\n[VICTORY] LIVE SDR GATEWAY WORKS!!!")

asyncio.run(test_live())
