"""
Wideband Capture with Digital Down Conversion (DDC)

Captures wide frequency range (up to 20 MHz) and uses software filtering
to extract individual client channels.

Phase 4 - Intelligence (Smart Scheduling)
"""

import numpy as np
from scipy import signal
from typing import Dict, List, Optional, Tuple
import logging
from dataclasses import dataclass

logger = logging.getLogger('wideband_capture')


@dataclass
class ChannelConfig:
    """Configuration for a single client channel"""
    client_id: str
    target_freq: float      # Target frequency in Hz
    channel_bw: float        # Channel bandwidth in Hz
    sample_rate: float       # Requested output sample rate in Hz


class DigitalDownConverter:
    """
    Digital Down Converter (DDC) for extracting a single channel
    from wideband IQ samples

    Process:
    1. Frequency shift (mix down to baseband)
    2. Low-pass filter (select channel)
    3. Decimate (reduce sample rate)
    """

    def __init__(
        self,
        center_freq: float,
        target_freq: float,
        wideband_sample_rate: float,
        channel_bandwidth: float,
        output_sample_rate: float
    ):
        """
        Initialize DDC

        Args:
            center_freq: Wideband capture center frequency (Hz)
            target_freq: Target channel frequency (Hz)
            wideband_sample_rate: Wideband sample rate (Hz)
            channel_bandwidth: Channel bandwidth to extract (Hz)
            output_sample_rate: Output sample rate (Hz)
        """
        self.center_freq = center_freq
        self.target_freq = target_freq
        self.wideband_sample_rate = wideband_sample_rate
        self.channel_bandwidth = channel_bandwidth
        self.output_sample_rate = output_sample_rate

        # Calculate frequency offset from wideband center
        self.freq_offset = target_freq - center_freq

        # Calculate decimation factor
        self.decimation = int(wideband_sample_rate / output_sample_rate)
        if self.decimation < 1:
            self.decimation = 1
            logger.warning(f"Decimation factor < 1, using 1 (no decimation)")

        # Design low-pass filter for channel extraction
        # Cutoff = channel_bandwidth / 2 (half bandwidth on each side)
        # Normalized to Nyquist frequency (sample_rate / 2)
        cutoff_normalized = (channel_bandwidth / 2) / (wideband_sample_rate / 2)

        # Ensure cutoff is valid (0 < cutoff < 1)
        if cutoff_normalized >= 1.0:
            cutoff_normalized = 0.95
            logger.warning(f"Cutoff frequency too high, clamping to 0.95 * Nyquist")

        # Design FIR filter (low-pass)
        # Using firwin with Hamming window (good balance of passband/stopband)
        numtaps = 64  # Filter length (higher = sharper cutoff, more CPU)

        try:
            self.filter_taps = signal.firwin(
                numtaps,
                cutoff_normalized,
                window='hamming',
                pass_zero='lowpass'
            )
            logger.debug(f"FIR filter designed: {numtaps} taps, cutoff={cutoff_normalized:.4f}")
        except Exception as e:
            logger.error(f"Filter design failed: {e}, using passthrough")
            self.filter_taps = np.array([1.0])  # Passthrough filter

        # Filter state for continuous filtering across calls
        self.filter_state = None

        logger.info(f"DDC initialized: {target_freq/1e6:.3f} MHz from wideband @ {center_freq/1e6:.3f} MHz")
        logger.info(f"  Offset: {self.freq_offset/1e6:+.3f} MHz")
        logger.info(f"  Decimation: {self.decimation}x ({wideband_sample_rate/1e6:.1f} → {output_sample_rate/1e6:.1f} MSPS)")

    def process(self, iq_samples: np.ndarray) -> np.ndarray:
        """
        Process wideband IQ samples to extract channel

        Args:
            iq_samples: Wideband IQ samples (complex numpy array)

        Returns:
            Filtered and decimated IQ samples for this channel
        """
        # Ensure complex array
        if not isinstance(iq_samples, np.ndarray):
            iq_samples = np.array(iq_samples, dtype=np.complex64)

        # Step 1: Frequency shift (mix down to baseband)
        # Multiply by exp(-2πj * freq_offset * t)
        t = np.arange(len(iq_samples)) / self.wideband_sample_rate
        shift = np.exp(-2j * np.pi * self.freq_offset * t)
        shifted = iq_samples * shift

        # Step 2: Low-pass filter (select channel bandwidth)
        # Use lfilter with state for continuous filtering
        if self.filter_state is None:
            # Initialize filter state
            filtered, self.filter_state = signal.lfilter(
                self.filter_taps,
                1.0,
                shifted,
                zi=signal.lfilter_zi(self.filter_taps, 1.0) * shifted[0]
            )
        else:
            # Continue filtering with previous state
            filtered, self.filter_state = signal.lfilter(
                self.filter_taps,
                1.0,
                shifted,
                zi=self.filter_state
            )

        # Step 3: Decimate (reduce sample rate)
        if self.decimation > 1:
            decimated = filtered[::self.decimation]
        else:
            decimated = filtered

        logger.debug(f"DDC processed: {len(iq_samples)} → {len(decimated)} samples")

        return decimated

    def reset(self):
        """Reset filter state (for new capture session)"""
        self.filter_state = None


class WidebandCapture:
    """
    Wideband capture manager that serves multiple clients from a single
    SDR capture using Digital Down Conversion.

    Example:
        wideband = WidebandCapture(153e6, 20e6, 20e6)  # Center at 153 MHz, 20 MHz BW
        wideband.add_client('A', 144e6, 2e6, 2e6)      # APRS @ 144 MHz
        wideband.add_client('B', 162e6, 2e6, 2e6)      # AIS @ 162 MHz

        raw_samples = hackrf.read_samples(...)          # Capture wideband
        client_samples = wideband.process_samples(raw_samples)
        # → {'A': filtered_144mhz, 'B': filtered_162mhz}
    """

    def __init__(
        self,
        center_freq: float,
        bandwidth: float,
        sample_rate: float
    ):
        """
        Initialize wideband capture

        Args:
            center_freq: Wideband capture center frequency (Hz)
            bandwidth: Total bandwidth to capture (Hz)
            sample_rate: SDR sample rate (Hz, typically 20 MSPS)
        """
        self.center_freq = center_freq
        self.bandwidth = bandwidth
        self.sample_rate = sample_rate

        # Per-client DDC filters
        self.ddcs: Dict[str, DigitalDownConverter] = {}

        # Client channel configurations
        self.channels: Dict[str, ChannelConfig] = {}

        logger.info(f"WidebandCapture initialized:")
        logger.info(f"  Center: {center_freq/1e6:.3f} MHz")
        logger.info(f"  Bandwidth: {bandwidth/1e6:.1f} MHz")
        logger.info(f"  Sample rate: {sample_rate/1e6:.1f} MSPS")
        logger.info(f"  Frequency range: {(center_freq-bandwidth/2)/1e6:.3f} - {(center_freq+bandwidth/2)/1e6:.3f} MHz")

    def can_add_client(self, target_freq: float) -> bool:
        """
        Check if a client frequency is within wideband capture range

        Args:
            target_freq: Client's requested frequency (Hz)

        Returns:
            True if frequency is within bandwidth
        """
        freq_offset = abs(target_freq - self.center_freq)
        return freq_offset <= self.bandwidth / 2

    def add_client(
        self,
        client_id: str,
        target_freq: float,
        channel_bandwidth: float,
        output_sample_rate: float
    ) -> bool:
        """
        Add a client to receive filtered samples

        Args:
            client_id: Client identifier
            target_freq: Client's requested frequency (Hz)
            channel_bandwidth: Channel bandwidth to extract (Hz)
            output_sample_rate: Output sample rate (Hz)

        Returns:
            True if client added successfully, False if frequency out of range
        """
        # Check if target frequency is within wideband capture range
        if not self.can_add_client(target_freq):
            logger.warning(f"Cannot add client {client_id}: {target_freq/1e6:.3f} MHz outside bandwidth")
            logger.warning(f"  Wideband range: {(self.center_freq-self.bandwidth/2)/1e6:.3f} - {(self.center_freq+self.bandwidth/2)/1e6:.3f} MHz")
            return False

        # Create channel configuration
        channel = ChannelConfig(
            client_id=client_id,
            target_freq=target_freq,
            channel_bw=channel_bandwidth,
            sample_rate=output_sample_rate
        )

        # Create Digital Down Converter for this client
        ddc = DigitalDownConverter(
            center_freq=self.center_freq,
            target_freq=target_freq,
            wideband_sample_rate=self.sample_rate,
            channel_bandwidth=channel_bandwidth,
            output_sample_rate=output_sample_rate
        )

        # Store
        self.channels[client_id] = channel
        self.ddcs[client_id] = ddc

        logger.info(f"Client {client_id} added to wideband capture @ {target_freq/1e6:.3f} MHz")
        logger.info(f"  Total clients: {len(self.channels)}")

        return True

    def remove_client(self, client_id: str) -> bool:
        """
        Remove a client from wideband capture

        Args:
            client_id: Client identifier

        Returns:
            True if client was removed
        """
        if client_id not in self.channels:
            return False

        del self.channels[client_id]
        del self.ddcs[client_id]

        logger.info(f"Client {client_id} removed from wideband capture")
        logger.info(f"  Remaining clients: {len(self.channels)}")

        return True

    def process_samples(self, raw_samples: bytes) -> Dict[str, bytes]:
        """
        Process raw wideband samples and extract per-client channels

        Args:
            raw_samples: Raw IQ samples from SDR (bytes, int8 I/Q interleaved)

        Returns:
            Dictionary of client_id → filtered samples (bytes, int8 I/Q interleaved)
        """
        # Parse IQ samples (int8, I/Q interleaved)
        iq = self._parse_iq(raw_samples)

        # Process each client DDC filter
        client_samples = {}

        for client_id, ddc in self.ddcs.items():
            # Apply DDC (frequency shift + filter + decimate)
            filtered_iq = ddc.process(iq)

            # Convert back to int8 bytes (I/Q interleaved)
            filtered_bytes = self._iq_to_bytes(filtered_iq)

            client_samples[client_id] = filtered_bytes

            logger.debug(f"Client {client_id}: {len(filtered_bytes)} bytes extracted")

        return client_samples

    def _parse_iq(self, raw_bytes: bytes) -> np.ndarray:
        """
        Parse raw IQ samples from int8 bytes to complex numpy array

        Args:
            raw_bytes: Raw IQ data (int8, I/Q interleaved)

        Returns:
            Complex IQ samples (numpy array of complex64)
        """
        # Parse as int8 array
        raw = np.frombuffer(raw_bytes, dtype=np.int8)

        # Separate I and Q
        i_samples = raw[0::2].astype(np.float32)  # Even indices
        q_samples = raw[1::2].astype(np.float32)  # Odd indices

        # Normalize to -1.0 to +1.0 range (int8 = -128 to +127)
        i_samples /= 128.0
        q_samples /= 128.0

        # Create complex samples
        iq_samples = i_samples + 1j * q_samples

        return iq_samples

    def _iq_to_bytes(self, iq_samples: np.ndarray) -> bytes:
        """
        Convert complex IQ samples to int8 bytes (I/Q interleaved)

        Args:
            iq_samples: Complex IQ samples (numpy array)

        Returns:
            Raw IQ bytes (int8, I/Q interleaved)
        """
        # Separate I and Q
        i_samples = np.real(iq_samples)
        q_samples = np.imag(iq_samples)

        # Scale to int8 range (-128 to +127)
        i_int8 = np.clip(i_samples * 127, -128, 127).astype(np.int8)
        q_int8 = np.clip(q_samples * 127, -128, 127).astype(np.int8)

        # Interleave I and Q
        interleaved = np.empty(len(i_int8) * 2, dtype=np.int8)
        interleaved[0::2] = i_int8
        interleaved[1::2] = q_int8

        return interleaved.tobytes()

    def get_client_count(self) -> int:
        """Get number of clients"""
        return len(self.channels)

    def get_clients(self) -> List[str]:
        """Get list of client IDs"""
        return list(self.channels.keys())

    def get_stats(self) -> Dict:
        """Get wideband capture statistics"""
        return {
            'center_freq': self.center_freq,
            'bandwidth': self.bandwidth,
            'sample_rate': self.sample_rate,
            'client_count': len(self.channels),
            'clients': {
                client_id: {
                    'target_freq': channel.target_freq,
                    'channel_bw': channel.channel_bw,
                    'output_sample_rate': channel.sample_rate,
                    'freq_offset': channel.target_freq - self.center_freq
                }
                for client_id, channel in self.channels.items()
            }
        }

    def reset(self):
        """Reset all DDC filter states"""
        for ddc in self.ddcs.values():
            ddc.reset()
        logger.info("All DDC filters reset")


def optimal_wideband_config(frequencies: List[float], max_bandwidth: float = 20e6) -> Optional[Tuple[float, float]]:
    """
    Calculate optimal wideband capture configuration for a set of frequencies

    Args:
        frequencies: List of client frequencies (Hz)
        max_bandwidth: Maximum wideband bandwidth (Hz)

    Returns:
        (center_freq, bandwidth) or None if frequencies don't fit
    """
    if not frequencies or len(frequencies) < 2:
        return None

    freq_min = min(frequencies)
    freq_max = max(frequencies)
    span = freq_max - freq_min

    # Check if frequencies fit within max bandwidth
    if span > max_bandwidth:
        return None

    # Center frequency (midpoint)
    center_freq = (freq_min + freq_max) / 2

    # Bandwidth (span + margin for channel bandwidth)
    # Add 20% margin for channel edges
    bandwidth = span * 1.2

    # Ensure bandwidth doesn't exceed max
    if bandwidth > max_bandwidth:
        bandwidth = max_bandwidth

    logger.info(f"Optimal wideband config calculated:")
    logger.info(f"  {len(frequencies)} frequencies: {freq_min/1e6:.3f} - {freq_max/1e6:.3f} MHz")
    logger.info(f"  Center: {center_freq/1e6:.3f} MHz, Bandwidth: {bandwidth/1e6:.1f} MHz")

    return center_freq, bandwidth
