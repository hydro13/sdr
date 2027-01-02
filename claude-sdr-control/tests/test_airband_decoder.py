"""Aviation voice (AM): channels, demodulation and squelch."""

import asyncio

import numpy as np
import pytest

from src.claude_sdr.decoders.airband_decoder import AirbandDecoder, channel_to_hz

RATE = 2_400_000


def am_signal(seconds=1.0, tone=1000, carrier=0.1, noise=0.02, offset=0.0, depth=0.8):
    """What the HackRF gives for an AM transmission, with its DC spike."""
    n = int(RATE * seconds)
    t = np.arange(n) / RATE
    rng = np.random.default_rng(1)
    hz = AirbandDecoder.TUNING_OFFSET + offset
    iq = carrier * (1 + depth * np.sin(2 * np.pi * tone * t)) * np.exp(2j * np.pi * hz * t)
    iq += noise * (rng.standard_normal(n) + 1j * rng.standard_normal(n)) + 0.1
    return iq.astype(np.complex64)


def demodulate(decoder, iq, block=AirbandDecoder.batch_samples):
    return np.concatenate([decoder.demodulate(iq[i:i + block])
                           for i in range(0, len(iq), block)])


def tone_share(audio, tone=1000):
    """Part of the audio power that is the tone."""
    power = np.abs(np.fft.rfft(audio * np.hanning(len(audio)))) ** 2
    freqs = np.fft.rfftfreq(len(audio), 1 / 48000)
    return power[np.abs(freqs - tone) < 10].sum() / power.sum()


@pytest.mark.parametrize('channel, hz', [
    (118.000, 118_000_000), (118.005, 118_000_000), (118.010, 118_008_333),
    (118.015, 118_016_667), (118.025, 118_025_000), (121.500, 121_500_000),
    (136.990, 136_991_667)])
def test_channel_name_to_frequency(channel, hz):
    assert channel_to_hz(channel) == pytest.approx(hz, abs=1)


@pytest.mark.parametrize('channel', [117.975, 137.0, 118.020, 118.0011, float('nan')])
def test_unknown_channels_are_refused(channel):
    with pytest.raises(ValueError):
        channel_to_hz(channel)


def test_hears_an_am_tone():
    audio = demodulate(AirbandDecoder(), am_signal())
    assert len(audio) == 48000
    assert tone_share(audio[9600:]) > 0.95
    assert 0.3 < np.abs(audio[9600:]).max() <= 1.0


def test_block_size_makes_no_difference_to_the_length_and_tone():
    audio = demodulate(AirbandDecoder(), am_signal(), block=100_003)
    assert len(audio) == 48000
    assert tone_share(audio[9600:]) > 0.95


def test_loudness_does_not_depend_on_signal_strength():
    def loudness(carrier):
        audio = demodulate(AirbandDecoder(), am_signal(carrier=carrier, noise=0.002))
        return np.std(audio[9600:])
    assert loudness(0.02) == pytest.approx(loudness(0.4), rel=0.1)


def test_silent_without_a_transmission():
    decoder = AirbandDecoder()
    assert not demodulate(decoder, am_signal(carrier=0)).any()
    assert not decoder.squelch_open


def test_neighbouring_channel_is_not_heard():
    decoder = AirbandDecoder()
    demodulate(decoder, am_signal(offset=25000 / 3))
    assert not decoder.squelch_open


def test_squelch_closes_after_the_transmission_and_can_be_switched_off():
    decoder = AirbandDecoder()
    demodulate(decoder, am_signal(0.5))
    assert decoder.squelch_open
    demodulate(decoder, am_signal(0.6, carrier=0))
    assert not decoder.squelch_open
    decoder.squelch_db = 0
    assert demodulate(decoder, am_signal(0.2, carrier=0)).any()


def test_audio_reaches_the_callback_as_pcm():
    received = []

    async def callback(pcm):
        received.append(pcm)

    decoder = AirbandDecoder()
    decoder.set_audio_callback(callback)
    asyncio.run(decoder.decode_iq(am_signal(0.1)))
    assert len(received[0]) == 2 * 4800


def test_wrong_channel_keeps_the_current_one():
    decoder = AirbandDecoder(121.5)
    with pytest.raises(ValueError):
        asyncio.run(decoder.change_channel(99.9))
    assert decoder.channel_mhz == 121.5
    assert decoder.frequency == 121_500_000 - AirbandDecoder.TUNING_OFFSET


def test_channels_received_already_need_no_retuning():
    decoder = AirbandDecoder(121.5)
    hackrf = decoder.frequency
    asyncio.run(decoder.change_channel(121.6))
    assert decoder.frequency == hackrf
    audio = demodulate(decoder, am_signal(offset=100_000))
    assert tone_share(audio[9600:]) > 0.95
    for channel in (121.2, 122.1):          # on the DC spike, and too far away
        decoder = AirbandDecoder(121.5)
        asyncio.run(decoder.change_channel(channel))
        assert decoder.frequency == channel * 1e6 - AirbandDecoder.TUNING_OFFSET


def test_spectrum_shows_the_carrier_and_not_the_dc_spike():
    decoder = AirbandDecoder()
    asyncio.run(decoder.decode_iq(am_signal(0.1)))
    levels = np.frombuffer(decoder.spectrum, np.uint8)
    middle = len(levels) // 2
    hz = (np.arange(len(levels)) - middle) * RATE / decoder.FFT_SIZE
    assert abs(hz[levels.argmax()] - AirbandDecoder.TUNING_OFFSET) < 1200
    assert levels[middle - 5:middle + 6].max() < 50         # 5 dB above the noise
