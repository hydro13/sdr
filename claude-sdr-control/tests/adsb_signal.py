"""Synthetic ADS-B: encode DF17 frames and modulate them to HackRF-style IQ."""

import math

import numpy as np
import pyModeS as pms

MODEL_RATE = 40_000_000
HALF_BIT = MODEL_RATE // 2_000_000   # 0.5 us
PREAMBLE_HALF_BITS = (0, 2, 7, 9)    # pulses at 0, 1, 3.5 and 4.5 us


def frame(icao: str, me_bits: str, df: int = 17, ca: int = 5) -> str:
    """Build a 112-bit extended squitter with a valid CRC."""
    assert len(me_bits) == 56
    head = f"{df:05b}{ca:03b}{int(icao, 16):024b}{me_bits}"
    body = f"{int(head, 2):022X}"
    return body + f"{pms.crc(body + '000000', encode=True):06X}"


def _cpr(lat: float, lon: float, odd: int, span: float):
    """Compact Position Reporting encoder (span 360 airborne, 90 surface)."""
    d_lat = span / (60 - odd)
    yz = math.floor(2**17 * ((lat % d_lat) / d_lat) + 0.5)
    r_lat = d_lat * (yz / 2**17 + math.floor(lat / d_lat))
    d_lon = span / max(pms.common.cprNL(r_lat) - odd, 1)
    xz = math.floor(2**17 * ((lon % d_lon) / d_lon) + 0.5)
    return yz % 2**17, xz % 2**17


def airborne(icao: str, lat: float, lon: float, alt: int, odd: int, **kw) -> str:
    n = (alt + 1000) // 25
    alt_bits = f"{n >> 4:07b}1{n & 15:04b}"
    yz, xz = _cpr(lat, lon, odd, 360.0)
    return frame(icao, f"{11:05b}000{alt_bits}0{odd}{yz:017b}{xz:017b}", **kw)


def surface(icao: str, lat: float, lon: float, odd: int) -> str:
    """Taxiing at 15 kt (movement 39), track 90 degrees."""
    yz, xz = _cpr(lat, lon, odd, 90.0)
    return frame(icao, f"{7:05b}{39:07b}1{32:07b}0{odd}{yz:017b}{xz:017b}")


def callsign(icao: str, text: str) -> str:
    chars = "#ABCDEFGHIJKLMNOPQRSTUVWXYZ##### ###############0123456789######"
    return frame(icao, f"{4:05b}000" + "".join(
        f"{chars.index(c):06b}" for c in text.ljust(8)))


def velocity(icao: str, east: int, north: int, vrate: int) -> str:
    """Ground speed components in knots, vertical rate in ft/min."""
    def signed(v, width):
        return f"{int(v < 0)}{abs(v) + 1:0{width}b}"
    vr = f"0{int(vrate < 0)}{abs(vrate) // 64 + 1:09b}"
    return frame(icao, f"{19:05b}{1:03b}00000" + signed(east, 10)
                 + signed(north, 10) + vr + "0" * 10)


def modulate(messages, offsets_us, duration_us: int, sample_rate: int = 4_000_000,
             filter_hz: float = 2.5e6, snr_db: float = 25.0,
             amplitude: float = 0.4, seed: int = 0) -> np.ndarray:
    """
    Place messages at the given start times and return complex64 IQ.

    Includes what a real receiver adds: arbitrary timing relative to the
    sample clock, a limited bandwidth, a carrier offset and noise. snr_db is
    measured in the 2.5 MHz filter HackRF selects at 4 MSPS.
    """
    rng = np.random.default_rng(seed)
    n = duration_us * MODEL_RATE // 1_000_000
    fine = np.zeros(n, dtype=np.complex64)
    for msg, start_us in zip(messages, offsets_us):
        bits = f"{int(msg, 16):0{len(msg) * 4}b}"
        halves = list(PREAMBLE_HALF_BITS)
        halves += [16 + 2 * i + (b == "0") for i, b in enumerate(bits)]
        origin = round(start_us * MODEL_RATE / 1e6)
        phase = np.exp(2j * np.pi * rng.random())
        for h in halves:
            a = origin + h * HALF_BIT
            fine[a:a + HALF_BIT] += amplitude * phase
    fine *= np.exp(2j * np.pi * 50e3 * np.arange(n) / MODEL_RATE)
    sigma = amplitude * 10 ** (-snr_db / 20) * np.sqrt(MODEL_RATE / 2.5e6 / 2)
    fine += sigma * (rng.standard_normal(n) + 1j * rng.standard_normal(n))
    spectrum = np.fft.fft(fine)
    freq = np.abs(np.fft.fftfreq(n, 1 / MODEL_RATE))
    spectrum /= np.sqrt(1 + (freq / (filter_hz / 2)) ** 10)
    return np.fft.ifft(spectrum)[::MODEL_RATE // sample_rate].astype(np.complex64)


def to_int8(iq: np.ndarray) -> bytes:
    """Interleaved int8 I/Q, the byte format HackRF hardware produces."""
    out = np.empty(2 * len(iq), dtype=np.int8)
    out[::2] = np.clip(np.round(iq.real * 128), -128, 127)
    out[1::2] = np.clip(np.round(iq.imag * 128), -128, 127)
    return out.tobytes()
