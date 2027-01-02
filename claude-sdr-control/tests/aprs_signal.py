"""Made-up APRS transmissions for the tests."""

import numpy as np

from src.claude_sdr.ax25 import checksum


def address(name, last=False, repeated=False):
    call, _, number = name.partition('-')
    return bytes(ord(c) << 1 for c in call.ljust(6)) + bytes([0x60 | int(number or 0) << 1 | last | repeated << 7])


def frame(sender, to, path, info):
    """An AX.25 frame without checksum; a * in the path means that it was repeated."""
    names = [to, sender, *path]
    return b''.join(address(name.rstrip('*'), i == len(names) - 1, name.endswith('*'))
                    for i, name in enumerate(names)) + b'\x03\xf0' + info


def tones(data, rate=48_000, flags=30, baud=1200.0, high=1.0):
    """Sound of a frame; high is the strength of the high tone."""
    data += checksum(data).to_bytes(2, 'little')
    bits, ones = [0, 1, 1, 1, 1, 1, 1, 0] * flags, 0
    for bit in np.unpackbits(np.frombuffer(data, np.uint8), bitorder='little'):
        bits.append(int(bit))
        ones = ones + 1 if bit else 0
        if ones == 5:
            bits.append(0)
            ones = 0
    bits += [0, 1, 1, 1, 1, 1, 1, 0] * 3
    levels = np.cumsum(1 - np.array(bits)) % 2              # a 0 changes the tone
    level = levels[np.minimum((np.arange(int(len(bits) * rate / baud)) * baud / rate).astype(int), len(bits) - 1)]
    phase = np.cumsum(np.where(level, 2200, 1200)) / rate
    return np.sin(2 * np.pi * phase) * np.where(level, high, 1)


def on_air(sounds, rate=2_400_000, offset=300_000, snr_db=20, seconds=None, seed=1):
    """FM samples at 2.4 MS/s of sounds at 48 kHz with silence between; snr_db in 15 kHz."""
    gap = np.zeros(12_000)
    audio = np.concatenate([part for sound in sounds for part in (gap, sound)] + [gap])
    on = np.concatenate([part for sound in sounds for part in (gap, gap[:0] + 1, np.ones(len(sound)))] + [gap])
    if seconds:
        size = int(seconds * 48_000)
        audio, on = (np.pad(x, (0, max(0, size - len(x))))[:size] for x in (audio, on))
    audio, on = np.repeat(audio, rate // 48_000), np.repeat(on, rate // 48_000)
    phase = (np.cumsum(3000 * audio) + offset * np.arange(len(audio))) / rate
    rng = np.random.default_rng(seed)
    noise = 10 ** (-snr_db / 20) * np.sqrt(rate / 15_000 / 2)
    x = on * np.exp(2j * np.pi * phase) + noise * (rng.standard_normal(len(on)) + 1j * rng.standard_normal(len(on)))
    return (x * 0.05).astype(np.complex64)
