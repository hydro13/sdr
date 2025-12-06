"""
Frequency Scheduler for SDR Gateway

Manages time-slicing and scheduling for multiple clients sharing a single SDR.

Phase 2 - Multi-Client Time Slicing
"""

import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, field
from collections import deque

# Import Phase 5 database logging
from database_logger import DatabaseLogger

logger = logging.getLogger('frequency_scheduler')

# Database logger (Phase 5)
db_logger = DatabaseLogger(user_id="sdr-gateway")


@dataclass
class ScheduleSlot:
    """A time slice allocation for a client"""
    client_id: str
    frequency: float
    sample_rate: float
    lna_gain: int
    vga_gain: int
    scheduled_at: datetime = field(default_factory=datetime.now)
    duration: float = 1.0  # seconds


class FrequencyScheduler:
    """
    Intelligent scheduler for multi-client SDR access

    Features:
    - Round-robin time slicing
    - Frequency grouping (minimize retunes)
    - Priority-based scheduling
    - Streaming mode support
    - Statistics tracking
    """

    def __init__(
        self,
        default_time_slice: float = 1.0,
        min_time_slice: float = 0.1,
        max_time_slice: float = 10.0
    ):
        """
        Initialize FrequencyScheduler

        Args:
            default_time_slice: Default time slice duration (seconds)
            min_time_slice: Minimum time slice duration (seconds)
            max_time_slice: Maximum time slice duration (seconds)
        """
        self.default_time_slice = default_time_slice
        self.min_time_slice = min_time_slice
        self.max_time_slice = max_time_slice

        # Scheduling state
        self.client_queue: deque = deque()  # Round-robin queue
        self.current_client: Optional[str] = None
        self.current_slice_start: Optional[datetime] = None
        self.current_slice_duration: float = default_time_slice

        # Client configurations (cache from ClientManager)
        self.client_configs: Dict[str, Dict] = {}

        # Statistics
        self.total_switches = 0
        self.total_retunes = 0  # Frequency changes
        self.last_frequency: Optional[float] = None

        logger.info(f"FrequencyScheduler initialized (time slice: {default_time_slice}s)")

    def add_client(
        self,
        client_id: str,
        frequency: float,
        sample_rate: float = 2e6,
        lna_gain: int = 32,
        vga_gain: int = 40,
        priority: int = 0
    ):
        """
        Add a client to the scheduling queue

        Args:
            client_id: Client ID
            frequency: Requested frequency (Hz)
            sample_rate: Sample rate (Hz)
            lna_gain: LNA gain (dB)
            vga_gain: VGA gain (dB)
            priority: Priority level (higher = more time slices)
        """
        # Store configuration
        self.client_configs[client_id] = {
            'frequency': frequency,
            'sample_rate': sample_rate,
            'lna_gain': lna_gain,
            'vga_gain': vga_gain,
            'priority': priority
        }

        # Add to queue (priority clients get multiple slots)
        slots_count = max(1, priority + 1)  # Priority 0 = 1 slot, priority 1 = 2 slots, etc.

        for _ in range(slots_count):
            self.client_queue.append(client_id)

        logger.info(f"Client {client_id} added to queue ({slots_count} slots, freq: {frequency/1e6:.3f} MHz)")
        logger.info(f"  Queue size: {len(self.client_queue)} slots, {len(self.client_configs)} unique clients")

    def remove_client(self, client_id: str) -> bool:
        """
        Remove a client from the scheduling queue

        Args:
            client_id: Client ID to remove

        Returns:
            True if client was found and removed
        """
        if client_id not in self.client_configs:
            return False

        # Remove all queue entries for this client
        self.client_queue = deque([cid for cid in self.client_queue if cid != client_id])

        # Remove config
        del self.client_configs[client_id]

        # If this was the current client, clear current state
        if self.current_client == client_id:
            self.current_client = None
            self.current_slice_start = None

        logger.info(f"Client {client_id} removed from queue")
        logger.info(f"  Queue size: {len(self.client_queue)} slots, {len(self.client_configs)} unique clients")

        return True

    def update_client_config(
        self,
        client_id: str,
        frequency: Optional[float] = None,
        sample_rate: Optional[float] = None,
        lna_gain: Optional[int] = None,
        vga_gain: Optional[int] = None,
        priority: Optional[int] = None
    ):
        """
        Update client configuration

        Args:
            client_id: Client ID
            frequency: New frequency (Hz)
            sample_rate: New sample rate (Hz)
            lna_gain: New LNA gain (dB)
            vga_gain: New VGA gain (dB)
            priority: New priority level
        """
        if client_id not in self.client_configs:
            logger.warning(f"Cannot update config for unknown client: {client_id}")
            return

        config = self.client_configs[client_id]

        if frequency is not None:
            config['frequency'] = frequency
        if sample_rate is not None:
            config['sample_rate'] = sample_rate
        if lna_gain is not None:
            config['lna_gain'] = lna_gain
        if vga_gain is not None:
            config['vga_gain'] = vga_gain

        # Priority change requires queue rebuild
        if priority is not None and priority != config['priority']:
            old_priority = config['priority']
            config['priority'] = priority

            # Rebuild queue with new priority
            self.remove_client(client_id)
            self.add_client(
                client_id,
                config['frequency'],
                config['sample_rate'],
                config['lna_gain'],
                config['vga_gain'],
                priority
            )

            logger.info(f"Client {client_id} priority changed: {old_priority} → {priority}")

    def should_switch(self) -> bool:
        """
        Check if it's time to switch to next client

        Returns:
            True if time slice has expired
        """
        if self.current_slice_start is None:
            return True

        elapsed = (datetime.now() - self.current_slice_start).total_seconds()
        return elapsed >= self.current_slice_duration

    def schedule_next(self) -> Optional[ScheduleSlot]:
        """
        Select next client for SDR access

        Uses round-robin with frequency grouping optimization:
        - If next client in queue has same frequency as current, prioritize (avoid retune)
        - Otherwise, rotate to next client

        Returns:
            ScheduleSlot with next client's configuration, or None if queue empty
        """
        if not self.client_queue:
            logger.warning("No clients in queue!")
            return None

        # Rotate queue
        next_client_id = self.client_queue.popleft()
        self.client_queue.append(next_client_id)  # Re-add to end (round-robin)

        # Get configuration
        config = self.client_configs[next_client_id]

        # Check if frequency changed (for statistics)
        if self.last_frequency is not None and config['frequency'] != self.last_frequency:
            self.total_retunes += 1
            logger.debug(f"Frequency retune: {self.last_frequency/1e6:.3f} → {config['frequency']/1e6:.3f} MHz")

        self.last_frequency = config['frequency']

        # Create schedule slot
        slot = ScheduleSlot(
            client_id=next_client_id,
            frequency=config['frequency'],
            sample_rate=config['sample_rate'],
            lna_gain=config['lna_gain'],
            vga_gain=config['vga_gain'],
            duration=self.current_slice_duration
        )

        # Update state
        self.current_client = next_client_id
        self.current_slice_start = datetime.now()
        self.total_switches += 1

        logger.debug(f"Scheduled: {next_client_id} @ {config['frequency']/1e6:.3f} MHz for {self.current_slice_duration}s")

        return slot

    def optimize_schedule(self) -> List[ScheduleSlot]:
        """
        Optimize schedule by grouping clients with same frequency

        This reduces the number of frequency retunes, improving efficiency.

        Returns:
            Optimized schedule (list of ScheduleSlots)
        """
        if not self.client_queue:
            return []

        # Group clients by frequency
        freq_groups: Dict[float, List[str]] = {}

        for client_id in self.client_queue:
            config = self.client_configs[client_id]
            freq = config['frequency']

            if freq not in freq_groups:
                freq_groups[freq] = []

            freq_groups[freq].append(client_id)

        # Create optimized schedule
        schedule = []

        for freq, client_ids in sorted(freq_groups.items()):
            for client_id in client_ids:
                config = self.client_configs[client_id]

                slot = ScheduleSlot(
                    client_id=client_id,
                    frequency=config['frequency'],
                    sample_rate=config['sample_rate'],
                    lna_gain=config['lna_gain'],
                    vga_gain=config['vga_gain'],
                    duration=self.current_slice_duration
                )

                schedule.append(slot)

        logger.info(f"Optimized schedule: {len(freq_groups)} frequency groups, {len(schedule)} total slots")

        return schedule

    def get_client_count(self) -> int:
        """
        Get number of unique clients in queue

        Returns:
            Number of unique clients
        """
        return len(self.client_configs)

    def get_queue_size(self) -> int:
        """
        Get total queue size (including priority duplicates)

        Returns:
            Total queue slots
        """
        return len(self.client_queue)

    def get_current_client(self) -> Optional[str]:
        """
        Get currently scheduled client ID

        Returns:
            Client ID or None
        """
        return self.current_client

    def get_time_remaining(self) -> float:
        """
        Get time remaining in current time slice

        Returns:
            Seconds remaining (0 if no current slice)
        """
        if self.current_slice_start is None:
            return 0.0

        elapsed = (datetime.now() - self.current_slice_start).total_seconds()
        remaining = max(0.0, self.current_slice_duration - elapsed)

        return remaining

    def get_stats(self) -> Dict:
        """
        Get scheduler statistics

        Returns:
            Statistics dictionary
        """
        return {
            'client_count': len(self.client_configs),
            'queue_size': len(self.client_queue),
            'current_client': self.current_client,
            'time_remaining': self.get_time_remaining(),
            'total_switches': self.total_switches,
            'total_retunes': self.total_retunes,
            'retune_ratio': self.total_retunes / max(1, self.total_switches),
            'default_time_slice': self.default_time_slice,
            'clients': {
                cid: {
                    'frequency': cfg['frequency'],
                    'sample_rate': cfg['sample_rate'],
                    'priority': cfg['priority']
                }
                for cid, cfg in self.client_configs.items()
            }
        }

    def reset(self):
        """
        Reset scheduler state (for testing)
        """
        self.client_queue.clear()
        self.client_configs.clear()
        self.current_client = None
        self.current_slice_start = None
        self.total_switches = 0
        self.total_retunes = 0
        self.last_frequency = None

        logger.info("Scheduler reset")

    # ========================================================================
    # PHASE 4: Smart Scheduling (Wideband Mode Detection)
    # ========================================================================

    def should_use_wideband(
        self,
        client_ids: Optional[List[str]] = None,
        max_bandwidth: float = 20e6
    ) -> Tuple[bool, Optional[float], Optional[List[str]]]:
        """
        Determine if wideband capture mode should be used

        Analyzes client frequencies to detect if wideband capture (Phase 4)
        would be beneficial. Wideband mode is beneficial when:
        1. Multiple clients (2+)
        2. Frequencies are close together (within max_bandwidth)
        3. More than 1 unique frequency (otherwise no benefit)

        Args:
            client_ids: List of client IDs to analyze (None = all clients)
            max_bandwidth: Maximum wideband bandwidth in Hz (default: 20 MHz)

        Returns:
            (use_wideband, optimal_center_freq, client_ids_in_group)
            - use_wideband: True if wideband mode is beneficial
            - optimal_center_freq: Optimal wideband center frequency (Hz)
            - client_ids_in_group: List of client IDs that fit in wideband
        """
        # Use all clients if not specified
        if client_ids is None:
            client_ids = list(self.client_configs.keys())

        # Need at least 2 clients for wideband to make sense
        if len(client_ids) < 2:
            return False, None, None

        # Get all client frequencies
        frequencies = [self.client_configs[cid]['frequency'] for cid in client_ids]
        unique_freqs = set(frequencies)

        # If all clients want same frequency, no benefit to wideband
        if len(unique_freqs) == 1:
            return False, None, None

        # Calculate frequency span
        freq_min = min(frequencies)
        freq_max = max(frequencies)
        span = freq_max - freq_min

        # Check if frequencies fit within max bandwidth
        if span <= max_bandwidth:
            # Calculate optimal center frequency (midpoint)
            center_freq = (freq_min + freq_max) / 2

            logger.info(f"Wideband mode beneficial:")
            logger.info(f"  {len(client_ids)} clients: {freq_min/1e6:.3f} - {freq_max/1e6:.3f} MHz")
            logger.info(f"  Span: {span/1e6:.1f} MHz (fits in {max_bandwidth/1e6:.0f} MHz)")
            logger.info(f"  Optimal center: {center_freq/1e6:.3f} MHz")

            return True, center_freq, client_ids

        else:
            logger.debug(f"Wideband not beneficial: span {span/1e6:.1f} MHz > {max_bandwidth/1e6:.0f} MHz")
            return False, None, None

    def find_wideband_groups(
        self,
        max_bandwidth: float = 20e6
    ) -> List[Tuple[float, List[str]]]:
        """
        Find optimal wideband frequency groups

        Analyzes all clients and groups them into wideband capture groups
        that minimize the number of SDR retunes.

        Algorithm:
        1. Sort clients by frequency
        2. Group nearby frequencies (within max_bandwidth)
        3. Calculate optimal center for each group

        Args:
            max_bandwidth: Maximum wideband bandwidth in Hz (default: 20 MHz)

        Returns:
            List of (center_freq, client_ids) tuples for each wideband group
        """
        if not self.client_configs:
            return []

        # Get all clients sorted by frequency
        clients_by_freq = sorted(
            self.client_configs.items(),
            key=lambda x: x[1]['frequency']
        )

        groups = []
        current_group = []

        for client_id, config in clients_by_freq:
            freq = config['frequency']

            if not current_group:
                # Start new group
                current_group.append((client_id, freq))
            else:
                # Check if this frequency fits in current group
                group_freqs = [f for _, f in current_group]
                group_min = min(group_freqs)
                group_max = max(group_freqs)

                # New span if we add this frequency
                new_span = max(group_max, freq) - min(group_min, freq)

                if new_span <= max_bandwidth:
                    # Fits in current group
                    current_group.append((client_id, freq))
                else:
                    # Doesn't fit - finalize current group, start new one
                    if len(current_group) >= 2:
                        # Only create group if 2+ clients (wideband benefit)
                        group_freqs = [f for _, f in current_group]
                        center = (min(group_freqs) + max(group_freqs)) / 2
                        client_ids = [cid for cid, _ in current_group]
                        groups.append((center, client_ids))

                    # Start new group with current client
                    current_group = [(client_id, freq)]

        # Finalize last group
        if len(current_group) >= 2:
            group_freqs = [f for _, f in current_group]
            center = (min(group_freqs) + max(group_freqs)) / 2
            client_ids = [cid for cid, _ in current_group]
            groups.append((center, client_ids))

        logger.info(f"Wideband grouping: {len(groups)} groups from {len(self.client_configs)} clients")
        for i, (center, client_ids) in enumerate(groups):
            freqs = [self.client_configs[cid]['frequency'] for cid in client_ids]
            span = max(freqs) - min(freqs)
            logger.info(f"  Group {i+1}: {center/1e6:.3f} MHz, {len(client_ids)} clients ({min(freqs)/1e6:.3f} - {max(freqs)/1e6:.3f} MHz)")

            # Log to database (Phase 5)
            db_logger.log_wideband_grouped(
                frequencies=freqs,
                client_ids=client_ids,
                bandwidth=span,
                center_frequency=center
            )

        return groups
