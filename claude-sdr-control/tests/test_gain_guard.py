"""Gain that goes down by itself when signals are too strong."""

import asyncio
import json

import numpy as np
import pytest
import websockets

import gateway_service
from gain_guard import MAX_HOLD, GainGuard
from src.claude_sdr.decoders.base import BaseDecoder

RATE = 2_400_000
BLOCK = 240_000


def samples(guard_gains, level_db, size=BLOCK, duty=1.0, seed=0):
    """A carrier as the HackRF delivers it; level_db is relative to full scale without gain."""
    rng = np.random.default_rng(seed)
    amplitude = 127 * 10 ** ((level_db + sum(guard_gains)) / 20)
    x = amplitude * np.exp(2j * np.pi * 0.0123 * np.arange(size)) * (np.arange(size) < duty * size)
    x = x + rng.standard_normal(size) + 1j * rng.standard_normal(size)
    return np.clip(np.round(np.stack((x.real, x.imag), -1)), -128, 127).astype(np.int8).tobytes()


def run(guard, level_db, seconds, duty=1.0):
    """Lowered gain after every block of 0.1 s."""
    course = []
    for _ in range(round(seconds * 10)):
        guard.check(samples(guard.gains(), level_db, duty=duty))
        course.append(guard.lowered_db)
    return course


def test_every_step_is_a_valid_gain():
    for lna, vga in ((40, 30), (40, 40), (32, 30), (0, 20), (16, 62), (40, 0), (24, 2)):
        guard = GainGuard(lna, vga, RATE)
        for guard.lowered_db in range(0, lna + vga + 1, 2):
            a, b = guard.gains()
            assert a % 8 == 0 and b % 2 == 0 and 0 <= a <= lna and 0 <= b <= vga
            assert lna + vga - a - b - guard.lowered_db in ((0,) if vga >= 8 else range(0, 8, 2))


@pytest.mark.parametrize('above, seconds', [(3, 0.5), (20, 1), (45, 1.5)])
def test_strong_signal_lowers_the_gain_quickly(above, seconds):
    guard = GainGuard(40, 30, RATE)
    course = run(guard, above - 70, seconds)
    assert above - 1 <= course[-1] <= above + 24
    assert run(guard, above - 70, 20)[-1] >= above - 3       # no swinging while it lasts
    assert not guard.overloaded


def test_short_transmission_counts_too():
    guard = GainGuard(32, 30, RATE)
    assert run(guard, -50, 1, duty=0.1)[-1] >= 11


@pytest.mark.parametrize('level, duty', [(-76, 1.0), (-120, 1.0), (-40, 0.004)])
def test_normal_signals_and_short_pulses_change_nothing(level, duty):
    assert set(run(GainGuard(40, 30, RATE), level, 5, duty)) == {0}


def test_gain_returns_in_small_steps():
    guard = GainGuard(40, 30, RATE)
    lowered = run(guard, -60, 1)[-1]
    course = [lowered] + run(guard, -120, 10 + lowered)
    assert course[90] == lowered and course[-1] == 0
    assert set(np.diff(course)) == {0, -2}


def test_signal_that_keeps_coming_back_is_awaited_longer():
    guard = GainGuard(40, 30, RATE)
    for _ in range(12):
        run(guard, -50, 1)
        guard._room = guard._hold           # instead of waiting
        run(guard, -120, 4)
    assert guard._hold == MAX_HOLD


def test_too_strong_with_the_lowest_gain_is_told_once():
    guard = GainGuard(40, 30, RATE)
    changes = [guard.check(samples(guard.gains(), 10, seed=i)) for i in range(40)]
    assert guard.overloaded and guard.gains() == (0, 0)
    assert sum(changes) <= 5 and not any(changes[-10:])
    assert guard.check(samples((0, 0), -20)) and not guard.overloaded


class Backend:
    """A HackRF near a strong transmitter."""
    connected, stream_bytes_dropped, level = True, 0, -50

    def __init__(self):
        self.set = []

    async def set_gains(self, lna, vga):
        self.set.append((lna, vga))

    async def read_stream(self, size):
        await asyncio.sleep(0.005)
        return samples(self.set[-1], self.level, size)

    async def nothing(self, *_):
        pass

    set_frequency = set_sample_rate = start_stream = stop_stream = nothing


def test_gateway_lowers_the_gain_and_tells_it():
    async def scenario():
        gateway = gateway_service.SDRGateway()
        gateway.hackrf_backend = Backend()
        async with websockets.serve(gateway.handler, 'localhost', 0) as listener:
            async with websockets.connect(
                    f'ws://localhost:{listener.sockets[0].getsockname()[1]}', max_size=None) as ws:
                await ws.recv()
                await ws.send(json.dumps({'action': 'start_stream', 'frequency': 120e6, 'sample_rate': RATE,
                                          'lna_gain': 40, 'vga_gain': 30, 'batch_samples': BLOCK}))
                assert json.loads(await ws.recv())['lowered_db'] == 0
                for _ in range(100):
                    message = await asyncio.wait_for(ws.recv(), 5)
                    if isinstance(message, str):
                        break
                assert json.loads(message) == {'type': 'gain', 'lowered_db': 24, 'overloaded': False}
                await ws.send(json.dumps({'action': 'stop_stream'}))
                while not isinstance(message := await ws.recv(), str) or 'stopped' not in message:
                    pass
        gateway.streaming_active = False
        if gateway.streaming_task:
            await gateway.streaming_task
        assert gateway.hackrf_backend.set[:2] == [(40, 30), (24, 22)]
        assert gateway.gain_state() == {'lowered_db': 0, 'overloaded': False}

    asyncio.run(scenario())


def test_decoder_remembers_the_state():
    decoder = BaseDecoder()
    decoder._set_gain_state({'type': 'gain', 'lowered_db': 24, 'overloaded': True})
    assert decoder.lowered_db == 24 and decoder.overloaded
    decoder._set_gain_state({})
    assert decoder.lowered_db == 0 and not decoder.overloaded
