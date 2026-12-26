"""Handover rules for a home pickup / delivery (pure: no frappe).

The two handovers of a home order are proven with short one-time codes:
the customer gives the pickup code when handing the pieces to the driver,
and gives the delivery code when receiving the clean pieces back.
"""
import hmac

CODE_LENGTH = 4
MAX_ATTEMPTS = 5
LOCK_SECONDS = 15 * 60
LONG_LOCK_AFTER = 15  # wrong codes in total on one order before the lock becomes a long one
LONG_LOCK_SECONDS = 24 * 60 * 60

_ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")


def new_code(randbelow):
	"""A 4-digit code from an injected random source (secrets.randbelow in the app)."""
	n = int(randbelow(9000))
	if not 0 <= n < 9000:
		raise ValueError("random source is out of range")
	return f"{1000 + n:04d}"


def normalize_code(value):
	"""Keep digits only and accept Arabic-Indic digits typed on an Arabic keyboard."""
	text = str(value or "").translate(_ARABIC_DIGITS)
	return "".join(ch for ch in text if ch in "0123456789")  # str.isdigit() also accepts other scripts and superscripts


def code_matches(supplied, expected):
	expected = normalize_code(expected)
	if len(expected) != CODE_LENGTH:
		return False
	return hmac.compare_digest(normalize_code(supplied), expected)


def stop_blocker(kind, stop_status, order_status, cancelled=False, picked_up=False):
	"""Return why a stop cannot be completed now, or None when it may proceed."""
	if stop_status != "Pending":
		return "already_closed"
	if cancelled:
		return "cancelled"
	if kind == "Pickup":
		if picked_up:
			return "already_picked"
		if order_status in ("Delivered", "Cancelled"):
			return "closed"
		return None
	if kind == "Delivery":
		if order_status == "Delivered":
			return "already_delivered"
		if order_status != "Ready":
			return "not_ready"
		return None
	return "unknown_kind"


def fail_blocker(kind, stop_status, picked_up=False):
	"""Return why a stop cannot be marked failed now, or None when it may proceed.

	A stop on a cancelled order can still be marked failed (with a reason) so the driver
	can clear it from their trip; it is never marked done."""
	if stop_status != "Pending":
		return "already_closed"
	if kind == "Pickup" and picked_up:
		return "already_picked"
	return None


def throttled_for(state, now):
	"""Seconds left on a handover-code lock, or 0 when a check is allowed."""
	try:
		until = float((state or {}).get("until") or 0)
	except (TypeError, ValueError):
		until = 0
	return max(0, int(until - now) + 1) if until > now else 0


def record_failure(state, now):
	"""Count a wrong code. The count is cumulative, so waiting a lock out never gives a clean slate:
	every MAX_ATTEMPTS wrong codes lock for LOCK_SECONDS, and from LONG_LOCK_AFTER on the lock lasts a day
	(a manager can still confirm with a reason)."""
	try:
		until = float((state or {}).get("until") or 0)
		fails = int((state or {}).get("fails") or 0)
	except (TypeError, ValueError):
		until, fails = 0, 0
	if until > now:  # already locked: the attempt is refused and not counted
		return {"fails": fails, "until": until}
	fails += 1
	if fails >= LONG_LOCK_AFTER:
		lock = LONG_LOCK_SECONDS
	elif fails % MAX_ATTEMPTS == 0:
		lock = LOCK_SECONDS
	else:
		lock = 0
	return {"fails": fails, "until": now + lock if lock else 0}
