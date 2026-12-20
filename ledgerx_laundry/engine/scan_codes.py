"""Which scanned codes belong to the laundry (pure: no frappe)."""
import re

_TAG = re.compile(r"^LO-\d{4}-\d{5}-\d{2}$")
_ORDER = re.compile(r"^LO-\d{4}-\d{5}$")


def parse(code):
	"""Return ("tag", code) for a piece tag, ("order", code) for an order name, or None."""
	text = (code or "").strip().upper() if isinstance(code, str) else ""
	if _TAG.match(text):
		return ("tag", text)
	if _ORDER.match(text):
		return ("order", text)
	return None
