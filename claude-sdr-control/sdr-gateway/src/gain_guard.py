"""
Lowers the gain by itself when signals are too strong for the HackRF.

Too much gain makes the samples hit their limits, and then nothing is readable
any more. The gain goes down within a few tenths of a second, and returns in
small steps once there is room again.

This does not limit what enters the antenna connector. The HackRF takes at most
-5 dBm there; only distance or an attenuator helps against more.
"""

import numpy as np

LIMIT = 127                 # largest sample value
NEAR_LIMIT = 90             # 3 dB below it
TOO_MANY = 0.01             # share of samples at the limit that is too much. Short pulses
                            # of nearby aircraft stay below it, and remain readable
SEVERE = 0.2                # share at which the gain goes down faster
RAISE_BELOW = 0.001         # share near the limit that leaves room for more gain
SETTLE = 0.3                # s until samples with the new gain arrive
HOLD = 10.0                 # s of room before the gain goes up, doubled after every
MAX_HOLD = 300.0            # time that this turned out to be too early
RAISE_EVERY = 1.0           # s between the steps up
CHECKED = 100_000           # sample values to look at per batch, which is plenty


class GainGuard:
    """Give it every batch of samples; it tells which gains to set."""

    def __init__(self, lna_gain: int, vga_gain: int, sample_rate: float):
        self.lna_gain = min(40, max(0, round(lna_gain / 8) * 8))
        self.vga_gain = min(62, max(0, vga_gain // 2 * 2))
        self.sample_rate = sample_rate
        self.lowered_db = 0
        self.overloaded = False         # too strong, even with the lowest gain
        self._hold = HOLD
        self._raised = False            # since the last time it was too strong
        self._wait = SETTLE             # s before the samples are judged again
        self._room = 0.0                # s with room for more gain

    def gains(self) -> tuple:
        """LNA and VGA gain; both go down about equally."""
        lna_cut = min(self.lna_gain, (self.lowered_db + 8) // 16 * 8)
        vga_cut = self.lowered_db - lna_cut
        if vga_cut > self.vga_gain:
            lna_cut += -(-(vga_cut - self.vga_gain) // 8) * 8
            vga_cut = self.lowered_db - lna_cut
        return self.lna_gain - lna_cut, self.vga_gain - max(0, vga_cut)

    def check(self, samples: bytes) -> bool:
        """Judge raw int8 samples; tells if the gains or the warning changed."""
        seconds = len(samples) / 2 / self.sample_rate
        if self._wait > 0:
            self._wait -= seconds
            return False
        values = np.frombuffer(samples, np.int8)
        values = values[::max(1, len(values) // CHECKED) | 1]       # odd, to see I and Q
        if not len(values):
            return False
        at_limit = np.mean((values >= LIMIT) | (values <= -LIMIT))
        if at_limit > TOO_MANY:
            return self._lower(24 if at_limit > SEVERE else 8)

        changed, self.overloaded = self.overloaded, False
        if not self.lowered_db:
            return changed
        if np.mean((values >= NEAR_LIMIT) | (values <= -NEAR_LIMIT)) > RAISE_BELOW:
            self._room = 0.0
            return changed
        self._room += seconds
        if self._room < self._hold:
            return changed
        self._room = self._hold - RAISE_EVERY
        self._raised = True
        self.lowered_db -= 2
        return True

    def _lower(self, step: int) -> bool:
        self._room = 0.0
        if self._raised:
            self._hold = min(MAX_HOLD, 2 * self._hold)
            self._raised = False
        most = self.lna_gain + self.vga_gain
        if self.lowered_db == most:
            changed, self.overloaded = not self.overloaded, True
            return changed
        self.lowered_db = min(most, self.lowered_db + step)
        self._wait = SETTLE
        return True
