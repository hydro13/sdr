"""
Antenna Advisor - Intelligent Antenna Recommendation System

Purpose: Recommend optimal antennas for frequency ranges and apps
Architecture: Database-driven advisory system using SharedData table

Key Features:
1. Antenna database (frequency ranges, characteristics, availability)
2. Multi-app conflict detection (wideband vs specialized)
3. Intelligent recommendations based on user inventory
4. Performance analysis (signal quality tracking)

Design Philosophy:
- Gateway implements core logic + database
- Website implements UI
- Antennas stored in SharedData table (cross-app resource)
"""

import logging
import json
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
from datetime import datetime
import uuid

logger = logging.getLogger('antenna_advisor')


@dataclass
class AntennaSpec:
    """Antenna specifications"""
    antenna_id: str  # Unique ID (e.g., "hackrf-ant500")
    name: str  # Human-readable name
    manufacturer: str
    model: str

    # Frequency characteristics
    freq_min: float  # MHz
    freq_max: float  # MHz
    vswr_bandwidth: float  # MHz (usable bandwidth with VSWR < 2:1)

    # Performance characteristics
    gain_dbi: float  # Antenna gain in dBi
    antenna_type: str  # 'omnidirectional', 'directional', 'telescopic', 'discone', etc.
    polarization: str  # 'vertical', 'horizontal', 'circular'

    # Physical characteristics
    connector_type: str  # 'SMA', 'BNC', 'N-type', etc.
    length_cm: Optional[float] = None

    # User inventory
    user_owned: bool = False  # Does user have this antenna?
    user_rating: Optional[int] = None  # User's rating (1-5 stars)
    user_notes: Optional[str] = None


@dataclass
class AntennaRecommendation:
    """Antenna recommendation result"""
    antenna: AntennaSpec
    score: float  # 0-100 (higher = better match)
    reasons: List[str]  # Why this antenna is recommended
    warnings: List[str]  # Potential issues (e.g., "Below optimal frequency range")


@dataclass
class TuningMeasurement:
    """Single measurement during auto-tune session"""
    length_cm: float
    snr_db: Optional[float]  # Signal-to-noise ratio
    rssi_dbm: Optional[float]  # Received signal strength
    quality_score: float  # Composite quality metric (0-100)
    timestamp: datetime


class TuningSession:
    """
    Interactive antenna tuning session

    Guides user through finding optimal antenna length by measuring
    real-world signal quality at different lengths.
    """

    def __init__(self, session_id: str, frequency: float, app_id: str, antenna_id: str, theoretical_optimal_cm: float):
        self.session_id = session_id
        self.frequency = frequency
        self.app_id = app_id
        self.antenna_id = antenna_id
        self.theoretical_optimal_cm = theoretical_optimal_cm

        self.measurements: List[TuningMeasurement] = []
        self.current_length_cm: Optional[float] = None
        self.best_length_cm: Optional[float] = None
        self.best_quality_score: float = 0

        self.started_at = datetime.now()
        self.status = 'active'  # 'active', 'completed', 'cancelled'

    def add_measurement(self, length_cm: float, snr_db: Optional[float], rssi_dbm: Optional[float]) -> Dict:
        """
        Add measurement and get next suggestion

        Returns:
            {
                'quality_score': float,
                'comparison': str,  # 'better', 'worse', 'first'
                'next_action': str,  # 'adjust', 'done'
                'suggestion': str,  # User instruction
                'confidence': str  # 'low', 'medium', 'high'
            }
        """
        # Calculate composite quality score from SNR and RSSI
        quality_score = self._calculate_quality_score(snr_db, rssi_dbm)

        # Create measurement
        measurement = TuningMeasurement(
            length_cm=length_cm,
            snr_db=snr_db,
            rssi_dbm=rssi_dbm,
            quality_score=quality_score,
            timestamp=datetime.now()
        )

        self.measurements.append(measurement)
        self.current_length_cm = length_cm

        # Update best if this is better
        if quality_score > self.best_quality_score:
            self.best_quality_score = quality_score
            self.best_length_cm = length_cm

        # Determine next suggestion
        return self._generate_next_suggestion(measurement)

    def _calculate_quality_score(self, snr_db: Optional[float], rssi_dbm: Optional[float]) -> float:
        """Calculate composite quality score (0-100)"""
        score = 0

        # SNR contribution (60% weight)
        if snr_db is not None:
            # Good SNR: >30 dB, Acceptable: 15-30 dB, Poor: <15 dB
            if snr_db >= 30:
                score += 60
            elif snr_db >= 15:
                score += 30 + (snr_db - 15) * 2  # Linear scale 15-30 dB
            else:
                score += max(0, snr_db * 2)  # Linear scale 0-15 dB

        # RSSI contribution (40% weight)
        if rssi_dbm is not None:
            # Good RSSI: >-60 dBm, Acceptable: -80 to -60 dBm, Poor: <-80 dBm
            if rssi_dbm >= -60:
                score += 40
            elif rssi_dbm >= -80:
                score += 20 + (rssi_dbm + 80)  # Linear scale -80 to -60 dBm
            else:
                score += max(0, (rssi_dbm + 100) * 2)  # Linear scale -100 to -80 dBm

        return min(100, score)

    def _generate_next_suggestion(self, current: TuningMeasurement) -> Dict:
        """Generate next tuning suggestion based on measurement history"""

        if len(self.measurements) == 1:
            # First measurement - baseline established
            return {
                'quality_score': current.quality_score,
                'comparison': 'first',
                'next_action': 'adjust',
                'suggestion': f"Baseline gemeten: {current.quality_score:.0f}/100. Probeer nu +5cm ({current.length_cm + 5:.0f} cm) om te zien of signal verbetert.",
                'confidence': 'low',
                'snr_db': current.snr_db,
                'rssi_dbm': current.rssi_dbm
            }

        # Get previous measurement
        previous = self.measurements[-2]

        # Determine if getting better or worse
        delta_quality = current.quality_score - previous.quality_score
        delta_length = current.length_cm - previous.length_cm

        if abs(delta_quality) < 3:
            comparison = 'similar'
        elif delta_quality > 0:
            comparison = 'better'
        else:
            comparison = 'worse'

        # Decide next action
        if current.quality_score >= 85:
            # Excellent signal - probably optimal
            self.status = 'completed'
            return {
                'quality_score': current.quality_score,
                'comparison': comparison,
                'next_action': 'done',
                'suggestion': f"PERFECT! Signal quality excellent ({current.quality_score:.0f}/100). Deze lengte ({current.length_cm:.0f} cm) is optimaal!",
                'confidence': 'high',
                'optimal_length_cm': current.length_cm,
                'snr_db': current.snr_db,
                'rssi_dbm': current.rssi_dbm
            }

        elif len(self.measurements) >= 5 and comparison == 'worse':
            # We've passed the optimum - go back to best
            self.status = 'completed'
            return {
                'quality_score': current.quality_score,
                'comparison': comparison,
                'next_action': 'done',
                'suggestion': f"Signal verslechtert. Optimaal was {self.best_length_cm:.0f} cm (score: {self.best_quality_score:.0f}/100). Stel antenne in op die lengte.",
                'confidence': 'high',
                'optimal_length_cm': self.best_length_cm,
                'snr_db': current.snr_db,
                'rssi_dbm': current.rssi_dbm
            }

        else:
            # Continue searching
            if comparison == 'better':
                # Keep going in same direction
                next_delta = delta_length  # Same direction
                confidence = 'medium'
                instruction = f"Signal verbetert! Ga door in deze richting: probeer {current.length_cm + next_delta:.0f} cm"
            elif comparison == 'worse':
                # Reverse direction
                next_delta = -delta_length * 0.5  # Reverse and smaller step
                confidence = 'medium'
                instruction = f"Signal verslechtert. Probeer andere richting: {current.length_cm + next_delta:.0f} cm"
            else:
                # Similar - try bigger step
                next_delta = 3 if delta_length > 0 else -3
                confidence = 'low'
                instruction = f"Signal ongeveer gelijk. Probeer grotere aanpassing: {current.length_cm + next_delta:.0f} cm"

            return {
                'quality_score': current.quality_score,
                'comparison': comparison,
                'next_action': 'adjust',
                'suggestion': instruction,
                'confidence': confidence,
                'snr_db': current.snr_db,
                'rssi_dbm': current.rssi_dbm
            }


class AntennaAdvisor:
    """
    Intelligent antenna recommendation system

    Recommends optimal antennas based on:
    1. Frequency range coverage
    2. App requirements (omnidirectional vs directional)
    3. User inventory (what user actually owns)
    4. Multi-app optimization (wideband vs specialized)
    5. Historical performance data
    """

    def __init__(self, db_connection=None):
        """
        Initialize antenna advisor

        Args:
            db_connection: Database connection (optional, for persistence)
        """
        self.db = db_connection

        # In-memory antenna database (loaded from DB or defaults)
        self.antennas: Dict[str, AntennaSpec] = {}

        # Performance tracking
        self.performance_history: Dict[str, List[Dict]] = {}  # antenna_id -> signal quality logs

        # Auto-tune sessions
        self.active_tuning_sessions: Dict[str, TuningSession] = {}  # session_id -> TuningSession

        # Configuration cache (in-memory, will be persisted to DB)
        self.compromise_cache: Dict[str, Dict] = {}  # cache_key -> config

        logger.info("AntennaAdvisor initialized")

        # Load antennas from database or use defaults
        if self.db:
            self._load_antennas_from_db()
        else:
            self._load_default_antennas()

    def recommend_antenna(
        self,
        frequency: float,
        app_id: str,
        app_requirements: Optional[Dict] = None,
        active_frequencies: Optional[List[float]] = None
    ) -> List[AntennaRecommendation]:
        """
        Recommend optimal antenna(s) for given frequency and app

        Args:
            frequency: Target frequency (Hz)
            app_id: App requesting antenna (e.g., 'adsb', 'aprs-rx')
            app_requirements: Optional app-specific requirements
                - antenna_type: 'omnidirectional', 'directional', etc.
                - gain_min: Minimum gain required
                - polarization: 'vertical', 'horizontal', 'circular'
            active_frequencies: Other apps' active frequencies (for multi-app optimization)

        Returns:
            List of AntennaRecommendation sorted by score (best first)
        """
        freq_mhz = frequency / 1e6

        logger.info(f"[ANTENNA ADVISOR] Recommend for {app_id} @ {freq_mhz:.3f} MHz")

        recommendations = []

        for antenna in self.antennas.values():
            score, reasons, warnings = self._evaluate_antenna(
                antenna, freq_mhz, app_id, app_requirements, active_frequencies
            )

            if score > 0:  # Only include usable antennas
                recommendations.append(AntennaRecommendation(
                    antenna=antenna,
                    score=score,
                    reasons=reasons,
                    warnings=warnings
                ))

        # Sort by score (best first)
        recommendations.sort(key=lambda r: r.score, reverse=True)

        logger.info(f"[ANTENNA ADVISOR] Found {len(recommendations)} recommendations")
        for i, rec in enumerate(recommendations[:3], 1):  # Log top 3
            logger.info(f"  #{i}: {rec.antenna.name} (score: {rec.score:.1f})")

        return recommendations

    def _evaluate_antenna(
        self,
        antenna: AntennaSpec,
        freq_mhz: float,
        app_id: str,
        app_requirements: Optional[Dict],
        active_frequencies: Optional[List[float]]
    ) -> Tuple[float, List[str], List[str]]:
        """
        Evaluate antenna suitability

        Returns:
            (score, reasons, warnings)
        """
        score = 0.0
        reasons = []
        warnings = []

        # 1. Frequency coverage (50 points max)
        if antenna.freq_min <= freq_mhz <= antenna.freq_max:
            # Within range
            coverage_score = 50.0

            # Bonus for being centered in antenna's range
            antenna_center = (antenna.freq_min + antenna.freq_max) / 2
            freq_deviation = abs(freq_mhz - antenna_center)
            antenna_span = antenna.freq_max - antenna.freq_min

            if freq_deviation < (antenna_span * 0.2):
                # Within center 40% of range - optimal!
                coverage_score += 10.0
                reasons.append(f"Optimal frequency range (center: {antenna_center:.0f} MHz)")
            else:
                reasons.append(f"Within frequency range ({antenna.freq_min:.0f}-{antenna.freq_max:.0f} MHz)")

            score += coverage_score
        else:
            # Outside range but might still work (reduced performance)
            if freq_mhz < antenna.freq_min:
                gap_mhz = antenna.freq_min - freq_mhz
                if gap_mhz < 50:  # Within 50 MHz below
                    score += max(0, 20 - gap_mhz)  # Partial points
                    warnings.append(f"Below optimal range by {gap_mhz:.0f} MHz - reduced efficiency")
                else:
                    return 0.0, [], [f"Frequency {freq_mhz:.0f} MHz too low (antenna min: {antenna.freq_min:.0f} MHz)"]
            else:
                gap_mhz = freq_mhz - antenna.freq_max
                if gap_mhz < 50:  # Within 50 MHz above
                    score += max(0, 20 - gap_mhz)  # Partial points
                    warnings.append(f"Above optimal range by {gap_mhz:.0f} MHz - reduced efficiency")
                else:
                    return 0.0, [], [f"Frequency {freq_mhz:.0f} MHz too high (antenna max: {antenna.freq_max:.0f} MHz)"]

        # 2. User ownership (20 points bonus)
        if antenna.user_owned:
            score += 20.0
            reasons.append("You own this antenna")

        # 3. Antenna type matching (15 points max)
        if app_requirements and 'antenna_type' in app_requirements:
            required_type = app_requirements['antenna_type']
            if antenna.antenna_type == required_type:
                score += 15.0
                reasons.append(f"Perfect type match: {antenna.antenna_type}")
            elif antenna.antenna_type == 'omnidirectional' and required_type == 'directional':
                score += 5.0
                warnings.append("Omnidirectional antenna (directional recommended for better range)")

        # 4. Gain consideration (10 points max)
        if app_requirements and 'gain_min' in app_requirements:
            required_gain = app_requirements['gain_min']
            if antenna.gain_dbi >= required_gain:
                score += 10.0
                reasons.append(f"Sufficient gain: {antenna.gain_dbi} dBi")
            else:
                gain_deficit = required_gain - antenna.gain_dbi
                score += max(0, 10 - gain_deficit * 2)  # Penalty for low gain
                warnings.append(f"Gain {antenna.gain_dbi} dBi below recommended {required_gain} dBi")

        # 5. Multi-app optimization (5 points bonus)
        if active_frequencies and len(active_frequencies) > 0:
            # Check if this antenna can cover multiple active frequencies
            active_covered = sum(
                1 for f in active_frequencies
                if antenna.freq_min <= (f / 1e6) <= antenna.freq_max
            )

            if active_covered > 1:
                score += 5.0
                reasons.append(f"Can serve {active_covered} active apps with single antenna")

        # 6. User rating (5 points bonus)
        if antenna.user_rating:
            score += antenna.user_rating  # 1-5 stars
            reasons.append(f"User rating: {antenna.user_rating}/5 stars")

        return score, reasons, warnings

    def get_multi_app_recommendations(
        self,
        frequency_requests: List[Tuple[str, float]]  # (app_id, frequency)
    ) -> Dict:
        """
        Recommend antenna strategy for multiple concurrent apps

        Returns recommendations for:
        1. Single wideband antenna covering all frequencies
        2. Multiple specialized antennas per frequency
        3. Hybrid approach (some wideband, some specialized)

        Args:
            frequency_requests: List of (app_id, frequency) tuples

        Returns:
            {
                'strategy': 'wideband' | 'specialized' | 'hybrid',
                'recommendations': [...],
                'reasoning': str
            }
        """
        if not frequency_requests:
            return {'strategy': None, 'recommendations': [], 'reasoning': 'No active apps'}

        frequencies = [f for _, f in frequency_requests]
        freq_min_mhz = min(frequencies) / 1e6
        freq_max_mhz = max(frequencies) / 1e6
        freq_span_mhz = freq_max_mhz - freq_min_mhz

        logger.info(f"[MULTI-APP] Analyzing {len(frequencies)} frequencies (span: {freq_span_mhz:.1f} MHz)")

        # Find antennas that can cover entire span (wideband strategy)
        wideband_candidates = [
            ant for ant in self.antennas.values()
            if ant.freq_min <= freq_min_mhz and ant.freq_max >= freq_max_mhz
        ]

        # Find best specialized antenna per frequency
        specialized_recs = {}
        for app_id, frequency in frequency_requests:
            recs = self.recommend_antenna(frequency, app_id)
            if recs:
                specialized_recs[app_id] = recs[0]  # Best recommendation

        # Decide strategy
        if freq_span_mhz < 100 and wideband_candidates:
            # Narrow span + wideband antenna available → WIDEBAND strategy
            best_wideband = max(wideband_candidates, key=lambda a: a.gain_dbi if a.user_owned else a.gain_dbi - 10)

            return {
                'strategy': 'wideband',
                'antenna': {
                    'name': best_wideband.name,
                    'freq_range': f"{best_wideband.freq_min}-{best_wideband.freq_max} MHz",
                    'covers_all': True
                },
                'recommendations': [{
                    'app_id': app_id,
                    'frequency_mhz': freq / 1e6,
                    'antenna': best_wideband.name,
                    'shared': True
                } for app_id, freq in frequency_requests],
                'reasoning': f"Single {best_wideband.name} covers all {len(frequencies)} frequencies (span: {freq_span_mhz:.1f} MHz)"
            }

        elif specialized_recs:
            # SPECIALIZED strategy (dedicated antenna per app)
            return {
                'strategy': 'specialized',
                'recommendations': [{
                    'app_id': app_id,
                    'frequency_mhz': freq / 1e6,
                    'antenna': rec.antenna.name,
                    'score': rec.score,
                    'shared': False
                } for app_id, freq in frequency_requests if (rec := specialized_recs.get(app_id))],
                'reasoning': f"Wide frequency span ({freq_span_mhz:.1f} MHz) requires multiple specialized antennas"
            }

        else:
            # No good options
            return {
                'strategy': None,
                'recommendations': [],
                'reasoning': 'No suitable antennas found in database'
            }

    def add_antenna(self, antenna: AntennaSpec):
        """Add antenna to database"""
        self.antennas[antenna.antenna_id] = antenna

        if self.db:
            self._save_antenna_to_db(antenna)

        logger.info(f"[ANTENNA DB] Added: {antenna.name} ({antenna.freq_min}-{antenna.freq_max} MHz)")

    def update_user_inventory(self, antenna_id: str, owned: bool, rating: Optional[int] = None, notes: Optional[str] = None):
        """Update user's antenna inventory"""
        if antenna_id in self.antennas:
            self.antennas[antenna_id].user_owned = owned
            if rating is not None:
                self.antennas[antenna_id].user_rating = rating
            if notes is not None:
                self.antennas[antenna_id].user_notes = notes

            if self.db:
                self._save_antenna_to_db(self.antennas[antenna_id])

            logger.info(f"[ANTENNA DB] Updated inventory: {antenna_id} (owned={owned})")

    def _load_default_antennas(self):
        """Load default antenna database (HackRF stock + common antennas)"""
        logger.info("[ANTENNA DB] Loading default antenna database")

        # HackRF stock antennas
        self.add_antenna(AntennaSpec(
            antenna_id='hackrf-ant500',
            name='HackRF ANT500 (Stock)',
            manufacturer='Great Scott Gadgets',
            model='ANT500',
            freq_min=75,
            freq_max=1000,
            vswr_bandwidth=925,
            gain_dbi=0,
            antenna_type='telescopic',
            polarization='vertical',
            connector_type='SMA',
            length_cm=13,
            user_owned=True  # Assume user has stock antenna
        ))

        # Common discone (wideband RX)
        self.add_antenna(AntennaSpec(
            antenna_id='discone-25-1300',
            name='Discone 25-1300 MHz',
            manufacturer='Generic',
            model='D130',
            freq_min=25,
            freq_max=1300,
            vswr_bandwidth=1275,
            gain_dbi=2.0,
            antenna_type='discone',
            polarization='vertical',
            connector_type='N-type',
            length_cm=60,
            user_owned=False
        ))

        # ADS-B specialized (1090 MHz)
        self.add_antenna(AntennaSpec(
            antenna_id='adsb-1090',
            name='ADS-B Collinear 1090 MHz',
            manufacturer='FlightAware',
            model='ProStick Plus',
            freq_min=1080,
            freq_max=1100,
            vswr_bandwidth=20,
            gain_dbi=5.5,
            antenna_type='omnidirectional',
            polarization='vertical',
            connector_type='SMA',
            user_owned=False
        ))

        # VHF/UHF dual-band (for APRS, ham radio)
        self.add_antenna(AntennaSpec(
            antenna_id='diamond-x50',
            name='Diamond X50 VHF/UHF',
            manufacturer='Diamond',
            model='X50',
            freq_min=144,
            freq_max=440,
            vswr_bandwidth=296,
            gain_dbi=6.0,
            antenna_type='omnidirectional',
            polarization='vertical',
            connector_type='N-type',
            length_cm=150,
            user_owned=False
        ))

        logger.info(f"[ANTENNA DB] Loaded {len(self.antennas)} default antennas")

    def _load_antennas_from_db(self):
        """Load antennas from SharedData table"""
        # TODO: Implement database loading when DB connection available
        logger.info("[ANTENNA DB] Database loading not yet implemented - using defaults")
        self._load_default_antennas()

    def _save_antenna_to_db(self, antenna: AntennaSpec):
        """Save antenna to SharedData table"""
        # TODO: Implement database persistence
        logger.debug(f"[ANTENNA DB] Database save not yet implemented: {antenna.antenna_id}")

    def get_antenna_list(self) -> List[Dict]:
        """Get all antennas as JSON-serializable list"""
        return [
            {
                'antenna_id': ant.antenna_id,
                'name': ant.name,
                'manufacturer': ant.manufacturer,
                'model': ant.model,
                'freq_min': ant.freq_min,
                'freq_max': ant.freq_max,
                'gain_dbi': ant.gain_dbi,
                'antenna_type': ant.antenna_type,
                'polarization': ant.polarization,
                'connector_type': ant.connector_type,
                'user_owned': ant.user_owned,
                'user_rating': ant.user_rating,
                'user_notes': ant.user_notes
            }
            for ant in self.antennas.values()
        ]

    def calculate_telescopic_length(self, frequency: float, antenna_id: Optional[str] = None) -> Dict:
        """
        Calculate optimal telescopic antenna length for given frequency

        For telescopic antennas, calculates the ideal length based on wavelength:
        - Quarter-wave monopole: λ/4 (most common for telescopic)
        - Half-wave dipole: λ/2
        - 5/8 wave: (5/8)λ (better gain for VHF/UHF)

        Args:
            frequency: Target frequency (Hz)
            antenna_id: Specific telescopic antenna (default: use stock HackRF ANT500)

        Returns:
            {
                'frequency_mhz': float,
                'wavelength_cm': float,
                'optimal_lengths': {
                    'quarter_wave_cm': float,
                    'half_wave_cm': float,
                    'five_eighths_wave_cm': float
                },
                'recommended_length_cm': float,
                'antenna': {...},
                'instruction': str,
                'note': str
            }
        """
        # Speed of light (m/s)
        c = 299792458

        freq_mhz = frequency / 1e6

        # Calculate wavelength (λ = c / f)
        wavelength_m = c / frequency
        wavelength_cm = wavelength_m * 100

        # Calculate common antenna lengths
        quarter_wave_cm = wavelength_cm / 4
        half_wave_cm = wavelength_cm / 2
        five_eighths_wave_cm = (5/8) * wavelength_cm

        # Find antenna (default to HackRF stock)
        if antenna_id:
            antenna = self.antennas.get(antenna_id)
        else:
            # Default to stock HackRF antenna
            antenna = self.antennas.get('hackrf-ant500')

        if not antenna or antenna.antenna_type != 'telescopic':
            return {
                'error': 'Antenna not found or not telescopic type',
                'frequency_mhz': freq_mhz
            }

        # Determine best length based on frequency and antenna constraints
        max_length_cm = antenna.length_cm if antenna.length_cm else 100  # Default 100cm max

        # Recommendation logic:
        # 1. For VHF/UHF (30-1000 MHz): Quarter-wave is best (ground plane monopole)
        # 2. For HF (1-30 MHz): May need full extension
        # 3. Never exceed antenna's physical length

        if freq_mhz >= 30:
            # VHF/UHF: Quarter-wave monopole
            recommended = min(quarter_wave_cm, max_length_cm)
            antenna_config = "quarter-wave"
        else:
            # HF: Full extension usually needed
            recommended = max_length_cm
            antenna_config = "full extension"

        # Generate instruction
        if recommended >= max_length_cm:
            instruction = f"Schuif de antenne VOLLEDIG UIT (maximale lengte: {max_length_cm:.1f} cm)"
            note = f"Voor {freq_mhz:.1f} MHz is volledige lengte nodig (wavelength: {wavelength_cm:.1f} cm)"
        elif recommended < 5:
            instruction = f"Schuif de antenne VOLLEDIG IN ({recommended:.1f} cm)"
            note = f"Voor {freq_mhz:.1f} MHz (hoge frequentie) is korte antenne optimaal"
        else:
            instruction = f"Schuif de antenne uit tot ongeveer {recommended:.0f} cm lengte"
            note = f"Dit is de quarter-wave lengte voor {freq_mhz:.1f} MHz (wavelength: {wavelength_cm:.1f} cm)"

        # Add practical tips
        if freq_mhz >= 800:  # UHF (e.g., 1090 MHz ADS-B)
            instruction += " (relatief kort voor UHF)"
        elif freq_mhz >= 144:  # VHF (e.g., 144 MHz APRS)
            instruction += " (middenlengte voor VHF)"
        elif freq_mhz >= 30:  # Low VHF
            instruction += " (langer voor lage VHF)"
        else:  # HF
            instruction += " (maximale lengte voor HF)"

        return {
            'frequency_mhz': freq_mhz,
            'wavelength_cm': wavelength_cm,
            'optimal_lengths': {
                'quarter_wave_cm': quarter_wave_cm,
                'half_wave_cm': half_wave_cm,
                'five_eighths_wave_cm': five_eighths_wave_cm
            },
            'recommended_length_cm': recommended,
            'antenna_config': antenna_config,
            'antenna': {
                'antenna_id': antenna.antenna_id,
                'name': antenna.name,
                'max_length_cm': max_length_cm,
                'type': antenna.antenna_type
            },
            'instruction': instruction,
            'note': note,
            'warnings': self._get_telescopic_warnings(freq_mhz, recommended, quarter_wave_cm, max_length_cm)
        }

    def _get_telescopic_warnings(self, freq_mhz: float, recommended_cm: float, quarter_wave_cm: float, max_length_cm: float) -> List[str]:
        """Generate warnings for telescopic antenna configuration"""
        warnings = []

        # Warning: Antenna too short
        if recommended_cm < quarter_wave_cm * 0.5:
            warnings.append(f"Antenne is kort voor deze frequentie (ideaal: {quarter_wave_cm:.1f} cm) - verminderde efficientie verwacht")

        # Warning: Antenna at max length but still too short
        if recommended_cm >= max_length_cm and quarter_wave_cm > max_length_cm * 1.5:
            warnings.append(f"Antenne te kort voor optimale ontvangst (ideaal: {quarter_wave_cm:.1f} cm, max: {max_length_cm:.1f} cm)")
            warnings.append("Overweeg een langere antenne of gespecialiseerde antenne voor deze frequentie")

        # Info: Perfect match
        if abs(recommended_cm - quarter_wave_cm) < 2:  # Within 2cm of quarter-wave
            warnings.append("PERFECT: Antenne lengte komt overeen met quarter-wave resonantie!")

        return warnings

    def calculate_multi_app_telescopic_compromise(self, frequency_requests: List[Tuple[str, float]], antenna_id: Optional[str] = None, use_cache: bool = True, hardware_serial: Optional[str] = None, location: Optional[str] = None) -> Dict:
        """
        Calculate compromise telescopic antenna length for multiple apps

        When multiple apps need different frequencies, finds a compromise antenna length
        that can serve both (with trade-offs), or recommends using multiple antennas.

        **NEW**: Supports configuration caching for instant lookups!
        - First time: Calculate compromise (slow)
        - Subsequent times: Return cached config (instant ⚡)
        - Cache can be refined with auto-tune wizard
        - Cache can store location-specific optimizations
        - Hardware-specific: Different HackRF devices may need different lengths!

        Args:
            frequency_requests: List of (app_id, frequency) tuples
            antenna_id: Specific telescopic antenna (default: HackRF ANT500)
            use_cache: Check cache first before calculating (default: True)
            hardware_serial: HackRF serial number (for hardware-specific caching)
            location: Location tag for environment-specific optimization (optional)

        Returns:
            {
                'strategy': 'compromise' | 'separate_antennas',
                'apps': [...],  # Per-app analysis
                'compromise_length_cm': float (if strategy='compromise'),
                'instruction': str,
                'trade_offs': [...],  # Performance compromises
                'reasoning': str,
                'cached': bool,  # NEW: True if from cache
                'cache_key': str,  # NEW: Key for updating cache
                'location': str  # NEW: Location tag (optional)
            }
        """
        if not frequency_requests or len(frequency_requests) < 2:
            return {
                'error': 'Multi-app compromise requires at least 2 apps',
                'strategy': None
            }

        # Find antenna
        if antenna_id:
            antenna = self.antennas.get(antenna_id)
        else:
            antenna = self.antennas.get('hackrf-ant500')

        if not antenna or antenna.antenna_type != 'telescopic':
            return {
                'error': 'Antenna not found or not telescopic type',
                'strategy': None
            }

        max_length_cm = antenna.length_cm if antenna.length_cm else 100

        # Generate cache key (hardware-specific + location-specific)
        # Key format: "antenna_id|freq1,freq2,...|hardware_serial|location"
        sorted_frequencies = sorted([f for _, f in frequency_requests])
        freq_str = ','.join([f"{freq:.0f}" for freq in sorted_frequencies])
        hw_serial = hardware_serial if hardware_serial else "default"
        loc = location if location else "default"
        cache_key = f"{antenna.antenna_id}|{freq_str}|{hw_serial}|{loc}"

        # Check cache if enabled
        if use_cache and cache_key in self.compromise_cache:
            cached_config = self.compromise_cache[cache_key].copy()
            cached_config['cached'] = True
            cached_config['cache_key'] = cache_key
            logger.info(f"📦 Cache HIT: {cache_key} (instant lookup!)")
            return cached_config

        # Calculate optimal length for each app
        apps_analysis = []
        optimal_lengths = []

        for app_id, frequency in frequency_requests:
            result = self.calculate_telescopic_length(frequency, antenna_id)

            apps_analysis.append({
                'app_id': app_id,
                'frequency_mhz': frequency / 1e6,
                'optimal_length_cm': result['recommended_length_cm'],
                'wavelength_cm': result['wavelength_cm'],
                'quarter_wave_cm': result['optimal_lengths']['quarter_wave_cm']
            })

            optimal_lengths.append(result['recommended_length_cm'])

        # Calculate compromise length (geometric mean weighted towards quarter-wave resonances)
        # Using average of optimal lengths as starting point
        min_optimal = min(optimal_lengths)
        max_optimal = max(optimal_lengths)
        avg_optimal = sum(optimal_lengths) / len(optimal_lengths)

        # Compromise length: weighted average (favor middle ground)
        compromise_length = avg_optimal

        # Check if compromise is reasonable
        span = max_optimal - min_optimal
        max_deviation = max(abs(compromise_length - opt) for opt in optimal_lengths)

        # Decision logic:
        # If span > 2x shortest optimal → separate antennas recommended
        # If span > antenna max length → physically impossible
        # Otherwise → compromise possible (with trade-offs)

        if span > max_length_cm:
            # Physically impossible - frequencies too far apart
            result = {
                'strategy': 'separate_antennas',
                'apps': apps_analysis,
                'reasoning': f"Frequenties te ver uit elkaar: {span:.0f} cm spreiding vereist, maar antenne max is {max_length_cm:.0f} cm. Gebruik 2 aparte antennas.",
                'instruction': "NIET MOGELIJK met 1 telescopische antenne - gebruik gespecialiseerde antennas per app",
                'trade_offs': [
                    f"App 1 ({apps_analysis[0]['app_id']}) optimaal: {apps_analysis[0]['optimal_length_cm']:.0f} cm",
                    f"App 2 ({apps_analysis[1]['app_id']}) optimaal: {apps_analysis[1]['optimal_length_cm']:.0f} cm",
                    f"Verschil te groot voor compromis ({span:.0f} cm)"
                ],
                'cached': False,
                'cache_key': cache_key,
                'location': loc if loc != "default" else None
            }

            # Store in cache for future lookups
            self.compromise_cache[cache_key] = result.copy()
            logger.info(f"💾 Cache MISS: Calculated and cached {cache_key}")

            return result

        elif max_deviation / min_optimal > 1.5:
            # Compromise exists but performance significantly degraded
            efficiency_loss = (max_deviation / min_optimal) * 100

            result = {
                'strategy': 'compromise_with_warnings',
                'apps': apps_analysis,
                'compromise_length_cm': compromise_length,
                'instruction': f"Compromis mogelijk maar NIET IDEAAL: stel antenne in op {compromise_length:.0f} cm",
                'note': f"Deze lengte is een compromis tussen {min_optimal:.0f} cm en {max_optimal:.0f} cm",
                'reasoning': f"Beide apps kunnen werken, maar met prestatie-verlies (~{efficiency_loss:.0f}%). Overweeg 2 aparte antennas voor optimale prestaties.",
                'trade_offs': [
                    f"{apps_analysis[0]['app_id']}: {abs(compromise_length - apps_analysis[0]['optimal_length_cm']):.0f} cm afwijking van optimaal",
                    f"{apps_analysis[1]['app_id']}: {abs(compromise_length - apps_analysis[1]['optimal_length_cm']):.0f} cm afwijking van optimaal",
                    f"Beide apps werken, maar verminderde gain en efficientie",
                    "Alternatief: Wissel antenne lengte per app (handmatig)"
                ],
                'warnings': [
                    f"Compromis geeft {efficiency_loss:.0f}% prestatie-verlies",
                    "Voor optimale prestaties: gebruik 2 aparte antennas of wissel lengte per app"
                ],
                'cached': False,
                'cache_key': cache_key,
                'location': loc if loc != "default" else None
            }

            # Store in cache (can be refined with auto-tune wizard)
            self.compromise_cache[cache_key] = result.copy()
            logger.info(f"💾 Cache MISS: Calculated and cached {cache_key} (compromise with warnings)")

            return result

        else:
            # Reasonable compromise possible
            result = {
                'strategy': 'compromise',
                'apps': apps_analysis,
                'compromise_length_cm': compromise_length,
                'instruction': f"Compromis lengte: stel antenne in op {compromise_length:.0f} cm",
                'note': f"Deze lengte werkt redelijk voor beide apps (spreiding: {span:.0f} cm)",
                'reasoning': f"Frequenties dicht genoeg bij elkaar ({span:.0f} cm spreiding) voor werkbaar compromis.",
                'trade_offs': [
                    f"{apps_analysis[0]['app_id']}: {abs(compromise_length - apps_analysis[0]['optimal_length_cm']):.0f} cm van optimaal (acceptabel)",
                    f"{apps_analysis[1]['app_id']}: {abs(compromise_length - apps_analysis[1]['optimal_length_cm']):.0f} cm van optimaal (acceptabel)",
                    "Beide apps werken goed genoeg voor normale ontvangst"
                ],
                'warnings': [] if max_deviation < 5 else [
                    f"Kleine afwijking van optimaal ({max_deviation:.0f} cm) - verwacht licht verminderde prestaties"
                ],
                'cached': False,
                'cache_key': cache_key,
                'location': loc if loc != "default" else None
            }

            # Store in cache (good compromise worth remembering!)
            self.compromise_cache[cache_key] = result.copy()
            logger.info(f"💾 Cache MISS: Calculated and cached {cache_key} (good compromise)")

            return result


# Example usage
if __name__ == '__main__':
    # Configure logging
    logging.basicConfig(level=logging.INFO)

    advisor = AntennaAdvisor()

    print("\n=== Antenna Advisor - Example Usage ===\n")

    # Test 1: Recommend antenna for ADS-B (1090 MHz)
    print("Test 1: Recommend antenna for ADS-B @ 1090 MHz")
    recs = advisor.recommend_antenna(1090e6, 'adsb')
    print(f"  Top recommendation: {recs[0].antenna.name}")
    print(f"  Score: {recs[0].score:.1f}/100")
    print(f"  Reasons: {', '.join(recs[0].reasons)}")
    if recs[0].warnings:
        print(f"  Warnings: {', '.join(recs[0].warnings)}")
    print()

    # Test 2: Recommend antenna for APRS (144 MHz)
    print("Test 2: Recommend antenna for APRS @ 144 MHz")
    recs = advisor.recommend_antenna(144e6, 'aprs-rx')
    print(f"  Top recommendation: {recs[0].antenna.name}")
    print(f"  Score: {recs[0].score:.1f}/100")
    print(f"  Reasons: {', '.join(recs[0].reasons)}")
    print()

    # Test 3: Multi-app recommendations
    print("Test 3: Multi-app optimization (ADS-B + APRS)")
    multi_rec = advisor.get_multi_app_recommendations([
        ('adsb', 1090e6),
        ('aprs-rx', 144e6)
    ])
    print(f"  Strategy: {multi_rec['strategy']}")
    print(f"  Reasoning: {multi_rec['reasoning']}")
    print(f"  Recommendations:")
    for rec in multi_rec['recommendations']:
        print(f"    - {rec['app_id']}: {rec['antenna']}")
    print()

    # Test 4: List all antennas
    print("Test 4: Antenna database")
    antennas = advisor.get_antenna_list()
    print(f"  Total antennas: {len(antennas)}")
    for ant in antennas:
        print(f"    - {ant['name']}: {ant['freq_min']}-{ant['freq_max']} MHz, gain={ant['gain_dbi']} dBi, owned={ant['user_owned']}")
