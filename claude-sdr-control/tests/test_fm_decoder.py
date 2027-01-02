"""FM radio: sound, RDS and the search for stations, with a signal made to the standard."""

import asyncio

import numpy as np
import pytest

from src.claude_sdr.decoders.fm_decoder import FMDecoder, check_station, find_stations
from src.claude_sdr.rds import RdsGroups, RdsStation, character, remainder

RATE = 2.4e6
OFFSETS = (0x0FC, 0x198, 0x168, 0x1B4)


def block(word, offset):
    """26 bits: the word and its checkword."""
    value = word << 10
    value |= remainder(value) ^ offset
    return [value >> i & 1 for i in range(25, -1, -1)]


def group_bits(groups):
    return [bit for group in groups for word, offset in zip(group, OFFSETS) for bit in block(word, offset)]


def groups_of(name='TEST FM ', text='Artist - Song', pi=0x83C1, count=40):
    """Name (type 0A) and text (type 2A) in turn, pop music, with 88.3 and 99.2 MHz."""
    text = (text + '\r').ljust(64)
    groups = []
    for i in range(count):
        at = i % 4
        groups.append([pi, 1 << 10 | 10 << 5 | at, 8 << 8 | 117, ord(name[2 * at]) << 8 | ord(name[2 * at + 1])])
        at = i % 16
        a, b, c, d = map(ord, text[4 * at:4 * at + 4])
        groups.append([pi, 2 << 12 | 1 << 10 | 10 << 5 | at, a << 8 | b, c << 8 | d])
    return groups


def fm_signal(seconds, offset=300_000, groups=None, tone=1000, phase=0.7, noise=0.0, strength=0.3):
    """IQ samples of a stereo station next to the frequency of the HackRF."""
    t = np.arange(int(RATE * seconds)) / RATE
    sound = 0.4 * np.sin(2 * np.pi * tone * t) + 0.09 * np.sin(2 * np.pi * 19000 * t)
    if groups:
        levels = np.cumsum(group_bits(groups)) % 2 * 2 - 1
        at = t * 1187.5
        symbol = levels[at.astype(int) % len(levels)] * np.sin(2 * np.pi * at)
        sound += 0.05 * symbol * np.sin(2 * np.pi * 57000 * t + phase)
    iq = strength * np.exp(2j * np.pi * (75000 * np.cumsum(sound) / RATE + offset * t))
    if noise:
        random = np.random.default_rng(1)
        iq = iq + noise * (random.standard_normal(len(t)) + 1j * random.standard_normal(len(t)))
    return iq.astype(np.complex64)


def receive(decoder, iq):
    return np.concatenate([decoder.demodulate(iq[i:i + 240_000]) for i in range(0, len(iq), 240_000)])


def purity(audio, tone=1000):
    """Tone against everything else, in dB."""
    audio = audio[4800:]
    turning = np.exp(-2j * np.pi * tone * np.arange(len(audio)) / 48000)
    wanted = 2 * np.real(np.mean(audio * turning) * turning.conj())
    return 10 * np.log10(np.mean(wanted ** 2) / np.mean((audio - wanted) ** 2))


@pytest.mark.parametrize('phase', [0.0, 1.6])
def test_sound_name_and_text(phase):
    decoder = FMDecoder(95.8)
    audio = receive(decoder, fm_signal(5, groups=groups_of(), phase=phase, noise=0.05))
    assert len(audio) == 5 * 48000 and purity(audio) > 35
    assert decoder.rds.to_dict() == {
        'pi': '83C1', 'name': 'TEST FM', 'text': 'Artist - Song', 'program_type': 'Pop music',
        'traffic_programme': True, 'traffic_announcement': False, 'alternatives': [88.3, 99.2]}
    assert decoder.rds_quality > 0.95


def test_strong_neighbour_is_not_heard():
    iq = fm_signal(1) + fm_signal(1, offset=700_000, tone=400, strength=0.5)
    assert purity(receive(FMDecoder(95.8), iq)) > 35


def test_noise_gives_no_rds():
    random = np.random.default_rng(3)
    iq = (0.1 * (random.standard_normal(24_000_000) + 1j * random.standard_normal(24_000_000))).astype(np.complex64)
    decoder = FMDecoder(95.8)
    receive(decoder, iq)
    assert decoder.rds.pi is None and not decoder.rds.name


def test_random_bits_give_no_station():
    station, receiver = RdsStation(), RdsGroups()
    for group in receiver.process(np.random.default_rng(5).integers(0, 2, 200_000).tolist()):
        station.add(group)
    assert station.pi is None


def test_wrong_bits_are_corrected_or_left_out():
    bits = group_bits(groups_of(count=4))
    bits[104 * 4 + 26 * 3 + 5] ^= 1                         # one wrong bit in a name
    for i in (0, 3, 9, 14, 20):
        bits[104 * 6 + 26 * 3 + i] ^= 1                     # a block beyond repair
    groups = RdsGroups().process(bits)
    good = groups_of(count=4)
    assert groups[4] == good[4]
    assert groups[6] == [*good[6][:3], None]


def test_new_text_replaces_the_old_one_when_complete():
    station = RdsStation()
    for group in groups_of(text='First song', count=16):
        station.add(group)
    new = [[a, b | (1 << 4 if b >> 12 == 2 else 0), c, d] for a, b, c, d in groups_of(text='Second', count=16)]
    for group in new[:2]:
        station.add(group)
    assert station.text == 'First song'
    for group in new[2:]:
        station.add(group)
    assert station.text == 'Second'


def test_accented_characters():
    assert ''.join(map(character, (0x82, 0x91, 0x99, 0xFF, 0x41, 0x07))) == 'éäü A '


def test_stations_must_be_in_the_band():
    assert check_station(95.84) == 95.85
    for mhz in (87.4, 108.1, float('nan')):
        with pytest.raises(ValueError):
            check_station(mhz)


def test_stations_stand_out_from_their_surroundings():
    levels = {round(87.5 + i / 10, 1): 0.0 for i in range(206)}
    levels.update({95.7: 15.0, 95.8: 20.0, 95.9: 14.0, 101.1: 30.0, 103.0: 5.0})
    assert find_stations(levels) == [101.1, 95.8]
    assert find_stations({}) == []


def test_scan_finds_the_station_and_its_name():
    """The decoder gets what a HackRF at its frequency would receive of a station on 95.8."""
    async def scenario():
        decoder = FMDecoder(100.0)
        decoder.active = True
        found = []
        scan = asyncio.create_task(decoder.scan(lambda mhz, snr, rds: found.append((mhz, snr, rds.name))))
        await asyncio.sleep(0)
        groups, block_number = groups_of(), 0
        whole = {}
        while not scan.done():
            offset = round(95.8e6 - decoder.frequency)
            if abs(offset) < 1.1e6:
                if offset not in whole:
                    whole[offset] = fm_signal(4, offset, groups, noise=0.01)
                at = block_number % 40 * 240_000
                iq = whole[offset][at:at + 240_000]
            else:
                iq = fm_signal(0.1, strength=0, noise=0.01)
            # Interference on 103.0, without a pilot tone
            at = 103e6 - decoder.frequency
            if abs(at) < 1.1e6:
                t = (np.arange(240_000) + 240_000 * block_number) / RATE
                wide = 3 * np.sin(2 * np.pi * 9000 * t)
                iq = iq + (0.1 * np.exp(1j * (2 * np.pi * at * t + wide))).astype(np.complex64)
            block_number += 1
            await decoder.decode_iq(iq)
            await asyncio.sleep(0)
        await scan
        assert [(mhz, name) for mhz, _, name in found] == [(95.8, 'TEST FM')] and found[0][1] > 20
        assert decoder.station_mhz == 100.0 and decoder.scan_progress is None
    asyncio.run(scenario())
