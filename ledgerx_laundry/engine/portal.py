"""Customer portal rules (pure: no frappe).

The browser chooses what to clean and how the pieces are handed over; every price
comes from the service master the owner typed, never from the browser.
"""
import re

from .pricing import area as carpet_area, line_amount

FULFILLMENTS = ("Branch Drop-off", "Home Pickup & Delivery")
HOME = "Home Pickup & Delivery"
MAX_LINES = 30
MAX_QTY = 10000
MAX_KILOS = 1000
MAX_SIDE_METRES = 100
METHODS = ("Per Piece", "Per Kilo", "Per Square Metre")

_ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")


def is_home(fulfillment):
	return fulfillment == HOME


def source_for(fulfillment):
	"""A home order is picked up from the customer; a branch order is handed over at the counter."""
	return "Pickup" if is_home(fulfillment) else "Counter"


def clean_text(value, limit=140):
	"""Plain single-line text without markup or control characters, cut to a sane length."""
	text = str(value or "")
	text = re.sub(r"<[^>]*>", " ", text)
	text = re.sub(r"[\x00-\x1f\x7f]+", " ", text)
	return " ".join(text.split())[:limit].strip()


def clean_phone(value):
	raw = str(value or "").translate(_ARABIC_DIGITS).strip()
	digits = re.sub(r"\D", "", raw)
	if not 7 <= len(digits) <= 15:
		raise ValueError("Enter a valid phone number")
	return re.sub(r"[^0-9+\s()-]", "", raw).strip()[:30]


def _positive(value, message):
	if value in (None, ""):
		raise ValueError(message)
	try:
		number = float(value)
	except (TypeError, ValueError):
		raise ValueError(message) from None
	if number != number or number in (float("inf"), float("-inf")) or number <= 0:
		raise ValueError(message)
	return number


def normalize_line(line, services):
	"""One requested piece priced from the service master: the browser only chooses what and how many."""
	if not isinstance(line, dict):
		raise ValueError("Choose a service")
	name = str(line.get("service") or "").strip()
	service = (services or {}).get(name)
	if not service or service.get("pricing_method") not in METHODS:
		raise ValueError("This service is not available")
	try:
		rate = float(service.get("rate"))
	except (TypeError, ValueError):
		raise ValueError("This service is not available") from None
	if rate < 0:
		raise ValueError("This service is not available")
	method = service["pricing_method"]
	qty = _positive(line.get("qty", 1), "Quantity must be more than zero")
	if qty > MAX_QTY:
		raise ValueError("The quantity is too large")
	if method == "Per Piece" and qty != int(qty):
		raise ValueError("Pieces are counted in whole numbers")
	kilos = length = width = None
	area = 0.0
	if method == "Per Kilo":
		kilos = _positive(line.get("kilos"), "Enter the weight in kilos")
		if kilos > MAX_KILOS:
			raise ValueError("The weight is too large")
	elif method == "Per Square Metre":
		length = _positive(line.get("length"), "Enter the length and width")
		width = _positive(line.get("width"), "Enter the length and width")
		if length > MAX_SIDE_METRES or width > MAX_SIDE_METRES:
			raise ValueError("The size is too large")
		area = carpet_area(length, width)
	amount = line_amount(method, qty=qty, rate=rate, kilos=kilos, length=length, width=width)
	if rate > 0 and amount <= 0:
		raise ValueError("The amount is too small to price")  # a line must never round down to free
	return {
		"service": name,
		"description": clean_text(line.get("description"), 140) or None,
		"category": service.get("category"),
		"pricing_method": method,
		"qty": qty,
		"kilos": kilos,
		"length": length,
		"width": width,
		"area": area,
		"rate": rate,
		"amount": amount,
	}


def quote(lines, services, fulfillment, delivery_fee=0):
	"""Price a portal order request. Delivery fee is only added to a home pickup and delivery order."""
	if fulfillment not in FULFILLMENTS:
		raise ValueError("Choose how you will hand over the pieces")
	if not isinstance(lines, (list, tuple)) or not lines:
		raise ValueError("Add at least one piece")
	if len(lines) > MAX_LINES:
		raise ValueError("Too many pieces in one order")
	rows = [normalize_line(line, services) for line in lines]
	subtotal = round(sum(r["amount"] for r in rows), 2)
	try:
		fee = round(float(delivery_fee or 0), 2)
	except (TypeError, ValueError):
		fee = 0.0
	fee = fee if fee > 0 and is_home(fulfillment) else 0.0
	return {
		"fulfillment": fulfillment,
		"rows": rows,
		"subtotal": subtotal,
		"delivery_fee": fee,
		"total": round(subtotal + fee, 2),
	}


def reveal(fulfillment, status, cancelled=False, picked_up=False):
	"""Which handover codes the customer may see now. Only home orders have customer-visible codes."""
	if cancelled or status == "Cancelled" or not is_home(fulfillment):
		return {"pickup_code": False, "delivery_code": False}
	return {
		"pickup_code": (not picked_up) and status != "Delivered",
		"delivery_code": status == "Ready",
	}


def can_cancel(channel, cancelled, has_invoice, stages, picked_up=False):
	"""A customer may cancel a portal order only while every piece still waits at intake."""
	if cancelled or channel != "Portal" or has_invoice or picked_up:
		return False
	stages = list(stages or ())
	return bool(stages) and all(stage == "Received" for stage in stages)
