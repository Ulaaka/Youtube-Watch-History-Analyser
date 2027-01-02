"""
Server-side verification codes with expiry, attempt limit and resend cooldown.
Kept in memory, so it assumes a single app process.
"""
import hmac, threading, time
from utils.helpers import hash_code

LIFETIME, COOLDOWN, MAX_ATTEMPTS = 600, 60, 5
_pending = {}
_lock = threading.Lock()  # stops parallel guesses slipping past the attempt limit


def cooldown_left(key):
    entry = _pending.get(key)
    return max(0, int(COOLDOWN - (time.time() - entry["sent"]))) if entry else 0


def save_code(key, email, code):
    _pending[key] = {"email": email, "hash": hash_code(email, code), "sent": time.time(), "attempts": 0}


def check_code(key, code):
    """
    Returns (email, None) on success, otherwise (None, error message)
    """
    with _lock:
        return _check(key, code)


def _check(key, code):
    entry = _pending.get(key)
    if not entry:
        return None, "Please request a code first"
    if time.time() - entry["sent"] > LIFETIME:
        return None, "Code expired. Request a new one."
    if entry["attempts"] >= MAX_ATTEMPTS:
        return None, "Too many attempts. Request a new code."

    entry["attempts"] += 1
    if not hmac.compare_digest(entry["hash"], hash_code(entry["email"], code)):
        return None, "Incorrect code."

    _pending.pop(key)
    return entry["email"], None
