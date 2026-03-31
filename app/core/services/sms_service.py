"""
SMS Africa notification service
API: https://rest.mymobileapi.com/bulkmessages
Auth: HTTP Basic — username=api_key, password=api_secret
"""

import logging
import time
import threading
import urllib.request
import urllib.error
import json
import base64
from typing import Optional

logger = logging.getLogger(__name__)


class RateLimiter:
    """
    Thread-safe token bucket rate limiter.
    Default: max 10 SMS per 60 seconds.
    """
    def __init__(self, max_calls: int = 10, period_seconds: float = 60.0):
        self._max_calls = max_calls
        self._period = period_seconds
        self._calls: list[float] = []
        self._lock = threading.Lock()

    def is_allowed(self) -> bool:
        """Return True if a call is permitted right now, and record it."""
        with self._lock:
            now = time.monotonic()
            self._calls = [t for t in self._calls if now - t < self._period]
            if len(self._calls) < self._max_calls:
                self._calls.append(now)
                return True
            return False

    def seconds_until_next(self) -> float:
        with self._lock:
            if not self._calls:
                return 0.0
            oldest = min(self._calls)
            return max(0.0, self._period - (time.monotonic() - oldest))


class SmsService:
    """
    Sends SMS finish notifications via SMS Africa bulk message API.

    Deduplication: tracks (session_id, bib_nr) pairs — each participant only
    receives one SMS per session regardless of how many finishes are recorded.

    API endpoint: POST https://rest.mymobileapi.com/bulkmessages
    Authentication: HTTP Basic Auth (api_key : api_secret)
    """

    DEFAULT_API_URL    = "https://rest.mymobileapi.com/bulkmessages"
    DEFAULT_API_KEY    = "1761a5d3-e819-4c08-a1fd-e28c3c868445"
    DEFAULT_API_SECRET = "hbvsBOEa5aMegJqsHrpoZuzfmWmzKzkE"
    DEFAULT_SENDER_ID  = "ChipTimer"

    def __init__(
        self,
        api_key: str = "",
        api_secret: str = "",
        sender_id: str = "",
        api_url: str = "",
        custom_message: str = "",
        max_sms_per_minute: int = 10,
    ):
        self._api_key       = api_key    or self.DEFAULT_API_KEY
        self._api_secret    = api_secret or self.DEFAULT_API_SECRET
        self._sender_id     = sender_id  or self.DEFAULT_SENDER_ID
        self._api_url       = api_url    or self.DEFAULT_API_URL
        self._custom_message = custom_message.strip()
        self._rate_limiter  = RateLimiter(max_calls=max_sms_per_minute, period_seconds=60.0)

        # Per-session deduplication: session_id -> set of bib_nr strings already texted
        self._sms_sent_this_session: dict[str, set[str]] = {}
        self._dedup_lock = threading.Lock()

    # ─── Credential management ─────────────────────────────────────────────────

    def update_credentials(
        self,
        api_key: str,
        api_secret: str,
        sender_id: str,
        api_url: str = "",
        custom_message: str = "",
    ) -> None:
        """Update credentials and message template at runtime after user saves Settings."""
        self._api_key        = api_key    or self.DEFAULT_API_KEY
        self._api_secret     = api_secret or self.DEFAULT_API_SECRET
        self._sender_id      = sender_id  or self.DEFAULT_SENDER_ID
        self._api_url        = api_url    or self.DEFAULT_API_URL
        self._custom_message = custom_message.strip()
        logger.info(f"SmsService: credentials and message template updated, custom_message length={len(self._custom_message)}")

    # ─── Session deduplication ─────────────────────────────────────────────────

    def has_sms_been_sent(self, session_id: str, bib_nr: str) -> bool:
        """Return True if this bib has already received an SMS in this session."""
        with self._dedup_lock:
            return bib_nr in self._sms_sent_this_session.get(session_id, set())

    def _mark_sms_sent(self, session_id: str, bib_nr: str) -> None:
        with self._dedup_lock:
            if session_id not in self._sms_sent_this_session:
                self._sms_sent_this_session[session_id] = set()
            self._sms_sent_this_session[session_id].add(bib_nr)

    def mark_session_cleared(self, session_id: str) -> None:
        """
        Call this when a race session is stopped/cleared.
        Wipes the dedup set for that session so a fresh session can send again.
        """
        with self._dedup_lock:
            self._sms_sent_this_session.pop(session_id, None)
        logger.info(f"SmsService: cleared SMS dedup set for session {session_id}")

    # ─── Public send API ───────────────────────────────────────────────────────

    def send_finish_notification(
        self,
        session_id: str,
        mobile_nr: str,
        participant_name: str,
        race_name: str,
        elapsed_str: str,
        bib_nr: str,
        place: Optional[int] = None,
    ) -> bool:
        """
        Send a finish SMS to a participant.

        Checks:
          1. mobile_nr is present
          2. Not already sent to this bib in this session (dedup)
          3. Rate limit not exceeded

        The message is composed as:
          <custom_message (if set)>
          [blank line separator if custom message present]
          Results:
          <participant_name> completed <race_name> in <elapsed_str>[, Place #N].
          — ChipTimer
        """
        if not mobile_nr or not mobile_nr.strip():
            logger.debug(f"SmsService: no mobile number for bib {bib_nr}, skipping")
            return False

        # Deduplication check
        if self.has_sms_been_sent(session_id, bib_nr):
            logger.info(
                f"SmsService: SMS already sent to bib {bib_nr} in session "
                f"{session_id[:8]}… — suppressing duplicate"
            )
            return False

        # Rate limit check
        if not self._rate_limiter.is_allowed():
            wait = self._rate_limiter.seconds_until_next()
            logger.warning(
                f"SmsService: rate limit reached — SMS to bib {bib_nr} suppressed "
                f"(retry in {wait:.1f}s)"
            )
            return False

        to_number = self.normalise_number(mobile_nr.strip())
        message   = self._build_message(participant_name, race_name, elapsed_str, place)

        success = self._send(to_number, message)
        if success:
            self._mark_sms_sent(session_id, bib_nr)
        return success

    # ─── Test connection ───────────────────────────────────────────────────────

    def test_connection(self) -> tuple[bool, str]:
        """
        Validate credentials with a real API call to a safe test number.
        Returns (success: bool, human_readable_message: str).
        """
        try:
            payload = {
                "Messages": [
                    {
                        "Content": "ChipTimer connectivity test",
                        "Destination": "27000000000",
                        "Msisdn": "27000000000",
                    }
                ],
                "SendOptions": {
                    "SenderId": self._sender_id,
                }
            }
            status_code, body = self._post(payload)
            if status_code == 200:
                return True, "Connection successful — credentials are valid."
            elif status_code == 401:
                return False, "Authentication failed — check your API Key and Secret."
            else:
                return False, f"Unexpected response: HTTP {status_code}. Body: {body[:200]}"
        except Exception as e:
            return False, f"Connection error: {str(e)}"

    # ─── Internals ─────────────────────────────────────────────────────────────

    def _build_message(
        self,
        participant_name: str,
        race_name: str,
        elapsed_str: str,
        place: Optional[int],
    ) -> str:
        """
        Build the full SMS message.

        Structure:
          [custom personal message from user, if set]
          [blank line separator if custom message present]
          Results:
          <participant_name> completed <race_name> in <elapsed_str>[, Place #N].
          — ChipTimer
        """
        logger.debug(f"SmsService._build_message: custom_message present={bool(self._custom_message)}")
        
        parts = []

        if self._custom_message:
            parts.append(self._custom_message)
            parts.append("")  # blank separator line

        result_line = f"{participant_name} completed {race_name} in {elapsed_str}"
        if place:
            result_line += f", Place #{place}"
        result_line += "."

        parts.append("Results:")
        parts.append(result_line)
        parts.append("— ChipTimer")

        return "\n".join(parts)

    @staticmethod
    def normalise_number(raw: str) -> str:
        """
        Convert a South African mobile number to E.164 (no +).
        "0821234567" -> "27821234567"
        "+27821234567" -> "27821234567"
        "27821234567" -> "27821234567"
        """
        digits = "".join(c for c in raw if c.isdigit())
        if digits.startswith("27"):
            return digits
        if digits.startswith("0") and len(digits) == 10:
            return "27" + digits[1:]
        return digits

    def _send(self, to_number: str, message: str) -> bool:
        payload = {
            "Messages": [
                {
                    "Content": message,
                    "Destination": to_number,
                    "Msisdn": to_number,
                }
            ],
            "SendOptions": {
                "SenderId": self._sender_id,
            }
        }
        try:
            status_code, body = self._post(payload)
            if status_code == 200:
                logger.info(f"SmsService: SMS sent to {to_number[:6]}***")
                return True
            else:
                logger.error(f"SmsService: API error {status_code} for {to_number[:6]}***: {body[:300]}")
                return False
        except Exception as e:
            logger.error(f"SmsService: exception sending to {to_number[:6]}***: {e}")
            return False

    def _post(self, payload: dict) -> tuple[int, str]:
        """POST JSON using stdlib urllib — zero external dependencies."""
        body_bytes = json.dumps(payload).encode("utf-8")
        credentials = f"{self._api_key}:{self._api_secret}"
        encoded = base64.b64encode(credentials.encode("utf-8")).decode("utf-8")

        req = urllib.request.Request(self._api_url, data=body_bytes, method="POST")
        req.add_header("Content-Type", "application/json")
        req.add_header("Authorization", f"Basic {encoded}")

        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                return resp.status, resp.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode("utf-8", errors="replace")
