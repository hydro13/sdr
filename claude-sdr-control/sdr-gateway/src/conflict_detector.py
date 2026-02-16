"""
Conflict Detector - Streaming-v2 TANK Edition

Purpose: Detect and resolve conflicts when multiple apps request incompatible streams
Architecture: Smart arbiter that prevents gateway crashes and provides clear feedback

Key Responsibilities:
1. Detect frequency conflicts
2. Check wideband compatibility
3. Evaluate priority levels
4. Suggest alternatives

This is the BRAIN of the TANK - ensures gateway never crashes on impossible requests.
"""

import logging
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass

logger = logging.getLogger('conflict_detector')


@dataclass
class StreamRequest:
    """Represents a stream request from an app"""
    app_id: str
    frequency: float
    sample_rate: float
    lna_gain: int
    vga_gain: int
    priority: int = 5  # Default priority


@dataclass
class ConflictResult:
    """Result of conflict detection"""
    can_serve: bool
    conflict_type: Optional[str]  # None, 'frequency', 'mode', 'hardware'
    resolution: str  # 'accept', 'join', 'wideband', 'reject', 'queue', 'preempt'
    reason: str
    alternatives: List[Dict]


class ConflictDetector:
    """
    Intelligent conflict detector for SDR gateway

    Prevents gateway crashes by:
    - Detecting incompatible requests early
    - Providing clear rejection reasons
    - Suggesting viable alternatives
    """

    def __init__(self, wideband_bandwidth: float = 20e6):
        """
        Initialize conflict detector

        Args:
            wideband_bandwidth: Maximum wideband capture bandwidth (default: 20 MHz for HackRF)
        """
        self.wideband_bandwidth = wideband_bandwidth
        logger.info(f"ConflictDetector initialized (wideband: {wideband_bandwidth/1e6} MHz)")

    def check_request(
        self,
        request: StreamRequest,
        active_frequency: Optional[float],
        active_apps: List[str],
        streaming_active: bool
    ) -> ConflictResult:
        """
        Check if request can be served given current gateway state

        Args:
            request: Incoming stream request
            active_frequency: Currently active frequency (None if idle)
            active_apps: List of app IDs currently streaming
            streaming_active: Is capture loop running?

        Returns:
            ConflictResult with decision and alternatives
        """

        # Case 1: No active stream - always accept
        if not streaming_active or active_frequency is None:
            return ConflictResult(
                can_serve=True,
                conflict_type=None,
                resolution='accept',
                reason='No active streams - request accepted',
                alternatives=[]
            )

        # Case 2: Same frequency - join existing stream
        if abs(request.frequency - active_frequency) < 1000:  # Within 1 kHz tolerance
            return ConflictResult(
                can_serve=True,
                conflict_type=None,
                resolution='join',
                reason=f'Joining existing stream @ {active_frequency/1e6:.3f} MHz',
                alternatives=[]
            )

        # Case 3: Within wideband range - could use wideband capture
        freq_diff = abs(request.frequency - active_frequency)
        if freq_diff < (self.wideband_bandwidth / 2):
            return ConflictResult(
                can_serve=True,
                conflict_type=None,
                resolution='wideband',
                reason=f'Within wideband range of active stream',
                alternatives=[{
                    'type': 'wideband_capture',
                    'center_freq': (request.frequency + active_frequency) / 2,
                    'note': 'Both frequencies served from single wideband capture'
                }]
            )

        # Case 4: Incompatible frequency - CONFLICT!
        return self._handle_frequency_conflict(request, active_frequency, active_apps)

    def _handle_frequency_conflict(
        self,
        request: StreamRequest,
        active_frequency: float,
        active_apps: List[str]
    ) -> ConflictResult:
        """
        Handle frequency conflict - request cannot be served with current stream

        Returns rejection with alternatives
        """

        freq_diff_mhz = abs(request.frequency - active_frequency) / 1e6

        alternatives = [
            {
                'type': 'wait',
                'description': 'Wait for active streams to finish',
                'active_apps': active_apps,
                'active_frequency': active_frequency
            },
            {
                'type': 'change_frequency',
                'description': f'Change request to active frequency ({active_frequency/1e6:.3f} MHz)',
                'frequency': active_frequency
            }
        ]

        # Future: Add priority preemption alternative
        # if request.priority > active_priority:
        #     alternatives.append({
        #         'type': 'preempt',
        #         'description': 'Force stop lower priority streams (requires priority > current)'
        #     })

        return ConflictResult(
            can_serve=False,
            conflict_type='frequency',
            resolution='reject',
            reason=(
                f'Frequency conflict: Requested {request.frequency/1e6:.3f} MHz, '
                f'but H2 active @ {active_frequency/1e6:.3f} MHz ({freq_diff_mhz:.1f} MHz apart). '
                f'Cannot serve both with single H2.'
            ),
            alternatives=alternatives
        )

    def check_wideband_compatibility(
        self,
        frequencies: List[float]
    ) -> Tuple[bool, Optional[float]]:
        """
        Check if multiple frequencies can be served via wideband capture

        Args:
            frequencies: List of requested frequencies

        Returns:
            (compatible: bool, center_freq: Optional[float])
        """
        if not frequencies or len(frequencies) == 1:
            return True, frequencies[0] if frequencies else None

        freq_min = min(frequencies)
        freq_max = max(frequencies)
        span = freq_max - freq_min

        if span <= self.wideband_bandwidth:
            center_freq = (freq_min + freq_max) / 2
            logger.info(
                f"[WIDEBAND] Compatible: {len(frequencies)} frequencies within {span/1e6:.1f} MHz "
                f"(center: {center_freq/1e6:.3f} MHz)"
            )
            return True, center_freq
        else:
            logger.warning(
                f"[WIDEBAND] Incompatible: Span {span/1e6:.1f} MHz exceeds "
                f"bandwidth {self.wideband_bandwidth/1e6} MHz"
            )
            return False, None

    def format_conflict_message(self, result: ConflictResult) -> Dict:
        """
        Format conflict result as JSON message for client

        Returns:
            Dict suitable for JSON serialization
        """
        return {
            'type': 'conflict_detected' if not result.can_serve else 'request_accepted',
            'can_serve': result.can_serve,
            'conflict_type': result.conflict_type,
            'resolution': result.resolution,
            'reason': result.reason,
            'alternatives': result.alternatives
        }


# Example usage
if __name__ == '__main__':
    # Configure logging
    logging.basicConfig(level=logging.INFO)

    detector = ConflictDetector()

    # Test Case 1: Same frequency (should join)
    request1 = StreamRequest('looking-glass', 400e6, 2e6, 32, 40, 5)
    result1 = detector.check_request(request1, 400e6, ['adsb'], True)
    print(f"\nTest 1 (Same freq): {result1.resolution} - {result1.reason}")

    # Test Case 2: Different frequency (should conflict)
    request2 = StreamRequest('recon', 1090e6, 2e6, 32, 40, 5)
    result2 = detector.check_request(request2, 400e6, ['looking-glass'], True)
    print(f"\nTest 2 (Conflict): {result2.resolution} - {result2.reason}")
    print(f"  Alternatives: {len(result2.alternatives)}")
    for alt in result2.alternatives:
        print(f"    - {alt['type']}: {alt['description']}")

    # Test Case 3: Wideband compatible
    request3 = StreamRequest('app3', 405e6, 2e6, 32, 40, 5)
    result3 = detector.check_request(request3, 400e6, ['app1'], True)
    print(f"\nTest 3 (Wideband): {result3.resolution} - {result3.reason}")

    # Test Case 4: No active stream (should accept)
    request4 = StreamRequest('first-app', 1090e6, 2e6, 32, 40, 5)
    result4 = detector.check_request(request4, None, [], False)
    print(f"\nTest 4 (No stream): {result4.resolution} - {result4.reason}")
