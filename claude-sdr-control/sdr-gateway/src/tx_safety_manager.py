"""
TX Safety Manager - Triple-Lock Hardware Protection

Purpose: Prevent HackRF damage from TX without antenna
Architecture: 3-layer security system - ALL locks must be green to transmit

CRITICAL: HackRF TX without antenna = HARDWARE DAMAGE (RF amplifier burn-out)
          Gateway CANNOT detect antenna presence
          Therefore: Triple-lock system with explicit confirmations

Lock System:
  Lock 1: Admin Unlock       - Manual unlock via Dashboard/CLI
  Lock 2: Antenna Confirm    - Explicit "antenna connected" confirmation
  Lock 3: Per-Request Verify - Every TX request requires confirmation

Default: ALL LOCKED (TX impossible)
"""

import logging
from datetime import datetime, timedelta
from typing import Dict, Optional, List
from dataclasses import dataclass

logger = logging.getLogger('tx_safety')


@dataclass
class TXAttempt:
    """Record of TX attempt (for logging/auditing)"""
    timestamp: datetime
    client_id: str
    action: str  # e.g., 'start_tx', 'transmit_data'
    frequency: Optional[float]
    allowed: bool
    denial_reason: Optional[str]


class TXSafetyManager:
    """
    Triple-Lock TX Safety System

    Protects HackRF hardware from damage due to TX without antenna.

    Security Layers:
    1. Admin Lock - Manual unlock required (persistent until locked)
    2. Antenna Lock - Explicit antenna confirmation (expires after timeout)
    3. Request Lock - Per-request verification (one-time use)

    ALL THREE must be unlocked for TX to be allowed.
    """

    def __init__(self, antenna_confirm_timeout_minutes: int = 30):
        """
        Initialize TX Safety Manager

        Args:
            antenna_confirm_timeout_minutes: How long antenna confirmation is valid
        """
        # Lock 1: Admin unlock (persistent)
        self.admin_unlocked: bool = False
        self.admin_unlock_time: Optional[datetime] = None
        self.admin_unlock_by: Optional[str] = None  # Who unlocked

        # Lock 2: Antenna confirmation (expires)
        self.antenna_confirmed: bool = False
        self.antenna_confirm_time: Optional[datetime] = None
        self.antenna_confirm_by: Optional[str] = None
        self.antenna_confirm_timeout = timedelta(minutes=antenna_confirm_timeout_minutes)

        # Lock 3: Per-request authorization (one-time)
        self.pending_tx_requests: Dict[str, datetime] = {}  # request_id -> timestamp

        # Audit log
        self.tx_attempts: List[TXAttempt] = []

        logger.info("TXSafetyManager initialized (triple-lock protection)")
        logger.info(f"  Admin lock: LOCKED")
        logger.info(f"  Antenna lock: LOCKED (timeout: {antenna_confirm_timeout_minutes} min)")
        logger.info(f"  Request lock: LOCKED (per-request verification)")

    def unlock_admin(self, admin_id: str) -> Dict:
        """
        Unlock Admin Lock (Lock 1)

        Args:
            admin_id: ID of admin performing unlock

        Returns:
            dict: Status message
        """
        self.admin_unlocked = True
        self.admin_unlock_time = datetime.now()
        self.admin_unlock_by = admin_id

        logger.warning(f"[TX SAFETY] ADMIN LOCK UNLOCKED by {admin_id}")
        logger.warning(f"[TX SAFETY] TX capabilities now available (with remaining locks)")

        return {
            'type': 'lock_status',
            'lock': 'admin',
            'status': 'unlocked',
            'unlocked_by': admin_id,
            'unlocked_at': self.admin_unlock_time.isoformat(),
            'message': 'Lock 1/3 UNLOCKED: Admin authorization granted'
        }

    def lock_admin(self, admin_id: str) -> Dict:
        """
        Lock Admin Lock (Lock 1)

        Args:
            admin_id: ID of admin performing lock

        Returns:
            dict: Status message
        """
        self.admin_unlocked = False

        logger.info(f"[TX SAFETY] ADMIN LOCK LOCKED by {admin_id}")
        logger.info(f"[TX SAFETY] TX capabilities disabled")

        # Also clear antenna confirmation when admin locks
        if self.antenna_confirmed:
            self.antenna_confirmed = False
            logger.info(f"[TX SAFETY] Antenna confirmation cleared (admin lock)")

        return {
            'type': 'lock_status',
            'lock': 'admin',
            'status': 'locked',
            'locked_by': admin_id,
            'message': 'Lock 1/3 LOCKED: TX disabled'
        }

    def confirm_antenna(self, confirmer_id: str) -> Dict:
        """
        Confirm Antenna Connected (Lock 2)

        Args:
            confirmer_id: ID of person confirming antenna

        Returns:
            dict: Status message
        """
        if not self.admin_unlocked:
            logger.warning(f"[TX SAFETY] Antenna confirmation DENIED: Admin lock still locked")
            return {
                'type': 'error',
                'error_code': 'ADMIN_LOCK_REQUIRED',
                'message': 'Cannot confirm antenna: Admin lock must be unlocked first (Lock 1/3)',
                'locks_status': self.get_locks_status()
            }

        self.antenna_confirmed = True
        self.antenna_confirm_time = datetime.now()
        self.antenna_confirm_by = confirmer_id

        logger.warning(f"[TX SAFETY] ANTENNA CONFIRMED by {confirmer_id}")
        logger.warning(f"[TX SAFETY] Confirmation expires in {self.antenna_confirm_timeout.total_seconds()/60:.0f} minutes")

        return {
            'type': 'lock_status',
            'lock': 'antenna',
            'status': 'confirmed',
            'confirmed_by': confirmer_id,
            'confirmed_at': self.antenna_confirm_time.isoformat(),
            'expires_at': (self.antenna_confirm_time + self.antenna_confirm_timeout).isoformat(),
            'message': 'Lock 2/3 UNLOCKED: Antenna confirmed connected'
        }

    def revoke_antenna_confirmation(self, revoker_id: str) -> Dict:
        """
        Revoke antenna confirmation (Lock 2)

        Args:
            revoker_id: ID of person revoking

        Returns:
            dict: Status message
        """
        self.antenna_confirmed = False

        logger.info(f"[TX SAFETY] ANTENNA CONFIRMATION REVOKED by {revoker_id}")

        return {
            'type': 'lock_status',
            'lock': 'antenna',
            'status': 'revoked',
            'revoked_by': revoker_id,
            'message': 'Lock 2/3 LOCKED: Antenna confirmation revoked'
        }

    def authorize_tx_request(self, client_id: str, request_id: str) -> Dict:
        """
        Authorize specific TX request (Lock 3)

        Args:
            client_id: Client requesting TX
            request_id: Unique request identifier

        Returns:
            dict: Authorization result
        """
        # Check Lock 1: Admin
        if not self.admin_unlocked:
            logger.warning(f"[TX SAFETY] TX request DENIED: Admin lock locked")
            return {
                'type': 'error',
                'error_code': 'ADMIN_LOCK_REQUIRED',
                'message': 'TX DENIED: Admin lock must be unlocked first (Lock 1/3 LOCKED)',
                'locks_status': self.get_locks_status()
            }

        # Check Lock 2: Antenna (with timeout)
        if not self._is_antenna_confirmation_valid():
            logger.warning(f"[TX SAFETY] TX request DENIED: Antenna not confirmed or expired")
            return {
                'type': 'error',
                'error_code': 'ANTENNA_NOT_CONFIRMED',
                'message': 'TX DENIED: Antenna confirmation required or expired (Lock 2/3 LOCKED)',
                'locks_status': self.get_locks_status()
            }

        # Lock 3: Store as pending (requires explicit confirmation)
        self.pending_tx_requests[request_id] = datetime.now()

        logger.info(f"[TX SAFETY] TX request PENDING: {request_id} from {client_id}")
        logger.info(f"[TX SAFETY] Waiting for explicit confirmation (Lock 3/3)")

        return {
            'type': 'tx_authorization_pending',
            'request_id': request_id,
            'message': 'TX request pending: Explicit confirmation required (Lock 3/3)',
            'locks_status': self.get_locks_status(),
            'next_step': 'Send confirm_tx_request with this request_id'
        }

    def confirm_tx_request(self, request_id: str, client_id: str) -> Dict:
        """
        Confirm pending TX request (Unlock Lock 3)

        Args:
            request_id: Request to confirm
            client_id: Client confirming

        Returns:
            dict: Confirmation result
        """
        # Check if request exists
        if request_id not in self.pending_tx_requests:
            logger.warning(f"[TX SAFETY] TX confirmation FAILED: Unknown request_id {request_id}")
            return {
                'type': 'error',
                'error_code': 'UNKNOWN_REQUEST',
                'message': f'Unknown TX request: {request_id}'
            }

        # Remove from pending (one-time use!)
        self.pending_tx_requests.pop(request_id)

        logger.warning(f"[TX SAFETY] TX REQUEST CONFIRMED: {request_id} by {client_id}")
        logger.warning(f"[TX SAFETY] ALL LOCKS UNLOCKED - TX AUTHORIZED (ONE-TIME)")

        return {
            'type': 'tx_authorized',
            'request_id': request_id,
            'message': 'Lock 3/3 UNLOCKED: TX authorized (one-time)',
            'warning': 'CAUTION: Ensure antenna is connected before transmitting!'
        }

    def check_tx_allowed(self, client_id: str, action: str, frequency: Optional[float] = None) -> tuple[bool, Optional[str]]:
        """
        Check if TX is allowed (comprehensive check)

        Args:
            client_id: Client requesting TX
            action: TX action (e.g., 'start_tx')
            frequency: TX frequency (optional, for logging)

        Returns:
            (allowed: bool, denial_reason: Optional[str])
        """
        # Lock 1: Admin
        if not self.admin_unlocked:
            reason = "TX DENIED: Admin lock not unlocked (Lock 1/3 LOCKED)"
            self._log_attempt(client_id, action, frequency, False, reason)
            return False, reason

        # Lock 2: Antenna
        if not self._is_antenna_confirmation_valid():
            reason = "TX DENIED: Antenna not confirmed or expired (Lock 2/3 LOCKED)"
            self._log_attempt(client_id, action, frequency, False, reason)
            return False, reason

        # Lock 3: This check is for actions that bypass request flow
        # For proper TX, use authorize_tx_request + confirm_tx_request flow

        # If we get here, Locks 1+2 are unlocked but Lock 3 not verified
        reason = "TX DENIED: No explicit request confirmation (Lock 3/3 LOCKED)"
        self._log_attempt(client_id, action, frequency, False, reason)
        return False, reason

    def _is_antenna_confirmation_valid(self) -> bool:
        """Check if antenna confirmation is still valid (not expired)"""
        if not self.antenna_confirmed:
            return False

        if self.antenna_confirm_time is None:
            return False

        # Check timeout
        elapsed = datetime.now() - self.antenna_confirm_time
        if elapsed > self.antenna_confirm_timeout:
            logger.info(f"[TX SAFETY] Antenna confirmation EXPIRED (age: {elapsed.total_seconds()/60:.1f} min)")
            self.antenna_confirmed = False
            return False

        return True

    def get_locks_status(self) -> Dict:
        """
        Get current status of all locks

        Returns:
            dict: Lock states
        """
        antenna_valid = self._is_antenna_confirmation_valid()

        status = {
            'lock_1_admin': {
                'locked': not self.admin_unlocked,
                'unlocked_by': self.admin_unlock_by if self.admin_unlocked else None,
                'unlocked_at': self.admin_unlock_time.isoformat() if self.admin_unlock_time else None
            },
            'lock_2_antenna': {
                'locked': not antenna_valid,
                'confirmed_by': self.antenna_confirm_by if antenna_valid else None,
                'confirmed_at': self.antenna_confirm_time.isoformat() if self.antenna_confirm_time else None,
                'expires_at': (self.antenna_confirm_time + self.antenna_confirm_timeout).isoformat() if antenna_valid else None
            },
            'lock_3_request': {
                'locked': True,  # Always locked until explicit request
                'pending_requests': len(self.pending_tx_requests),
                'note': 'Per-request confirmation required'
            },
            'tx_allowed': False,  # Never allowed via simple check - requires full flow
            'message': self._get_lock_summary()
        }

        return status

    def _get_lock_summary(self) -> str:
        """Generate human-readable lock summary"""
        locks = []

        if not self.admin_unlocked:
            locks.append("Lock 1/3 LOCKED (Admin)")
        else:
            locks.append("Lock 1/3 UNLOCKED (Admin)")

        if not self._is_antenna_confirmation_valid():
            locks.append("Lock 2/3 LOCKED (Antenna)")
        else:
            locks.append("Lock 2/3 UNLOCKED (Antenna)")

        locks.append("Lock 3/3 LOCKED (Per-Request)")

        return " | ".join(locks)

    def _log_attempt(self, client_id: str, action: str, frequency: Optional[float],
                    allowed: bool, denial_reason: Optional[str]):
        """Log TX attempt for audit trail"""
        attempt = TXAttempt(
            timestamp=datetime.now(),
            client_id=client_id,
            action=action,
            frequency=frequency,
            allowed=allowed,
            denial_reason=denial_reason
        )

        self.tx_attempts.append(attempt)

        # Keep last 1000 attempts
        if len(self.tx_attempts) > 1000:
            self.tx_attempts = self.tx_attempts[-1000:]

    def get_audit_log(self, limit: int = 100) -> List[Dict]:
        """
        Get recent TX attempts

        Args:
            limit: Max number of attempts to return

        Returns:
            list: Recent attempts
        """
        recent = self.tx_attempts[-limit:]

        return [
            {
                'timestamp': attempt.timestamp.isoformat(),
                'client_id': attempt.client_id,
                'action': attempt.action,
                'frequency': attempt.frequency,
                'allowed': attempt.allowed,
                'denial_reason': attempt.denial_reason
            }
            for attempt in recent
        ]


# Example usage
if __name__ == '__main__':
    # Configure logging
    logging.basicConfig(level=logging.INFO)

    safety = TXSafetyManager(antenna_confirm_timeout_minutes=30)

    print("\n=== TX Safety Manager - Triple-Lock Test ===\n")

    # Test 1: Try TX without any unlocks (should DENY)
    print("Test 1: TX attempt with all locks LOCKED")
    allowed, reason = safety.check_tx_allowed('app1', 'start_tx', 433e6)
    print(f"  Result: {'ALLOWED' if allowed else 'DENIED'}")
    print(f"  Reason: {reason}\n")

    # Test 2: Unlock admin
    print("Test 2: Unlock admin lock")
    result = safety.unlock_admin('admin-dashboard')
    print(f"  {result['message']}\n")

    # Test 3: Try TX (should still DENY - antenna not confirmed)
    print("Test 3: TX attempt with admin unlocked, antenna locked")
    allowed, reason = safety.check_tx_allowed('app1', 'start_tx', 433e6)
    print(f"  Result: {'ALLOWED' if allowed else 'DENIED'}")
    print(f"  Reason: {reason}\n")

    # Test 4: Confirm antenna
    print("Test 4: Confirm antenna connected")
    result = safety.confirm_antenna('robin')
    print(f"  {result['message']}\n")

    # Test 5: Authorize request (creates pending)
    print("Test 5: Authorize TX request (Lock 3 - pending)")
    result = safety.authorize_tx_request('app1', 'tx-req-001')
    print(f"  {result['message']}")
    print(f"  Next: {result.get('next_step')}\n")

    # Test 6: Confirm request (final unlock)
    print("Test 6: Confirm TX request (unlock Lock 3)")
    result = safety.confirm_tx_request('tx-req-001', 'app1')
    print(f"  {result['message']}")
    print(f"  Warning: {result.get('warning')}\n")

    # Test 7: Get lock status
    print("Test 7: Current lock status")
    status = safety.get_locks_status()
    print(f"  {status['message']}\n")

    # Test 8: Get audit log
    print("Test 8: Audit log")
    log = safety.get_audit_log(limit=5)
    print(f"  Recent attempts: {len(log)}")
    for entry in log:
        print(f"    {entry['timestamp']}: {entry['action']} - {'ALLOWED' if entry['allowed'] else 'DENIED'}")
