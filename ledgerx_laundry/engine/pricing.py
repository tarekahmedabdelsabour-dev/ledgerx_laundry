"""Prices (pure). Every rate and percentage is typed by the owner; nothing here knows a price."""

METHODS = ("Per Piece", "Per Kilo", "Per Square Metre")


def _num(v, name):
	try:
		v = float(v)
	except (TypeError, ValueError):
		raise ValueError(f"{name} is missing") from None
	if v < 0:
		raise ValueError(f"{name} cannot be negative")
	return v


def area(length, width):
	"""Square metres of one carpet."""
	return round(_num(length, "length") * _num(width, "width"), 3)


def line_amount(method, qty, rate, kilos=None, length=None, width=None):
	if method not in METHODS:
		raise ValueError(f"unknown pricing method {method}")
	rate = _num(rate, "rate")
	qty = _num(qty, "quantity")
	if method == "Per Piece":
		return round(qty * rate, 2)
	if method == "Per Kilo":
		k = _num(kilos, "kilos")
		if k <= 0:
			raise ValueError("kilos must be more than zero")
		return round(k * rate, 2)
	a = area(length, width)
	if a <= 0:
		raise ValueError("length and width must be more than zero")
	return round(qty * a * rate, 2)


def order_totals(lines, express, express_pct, discount, delivery_fee):
	subtotal = round(sum(_num(x, "line") for x in lines or ()), 2)
	pct = _num(express_pct or 0, "express percentage")
	extra = round(subtotal * pct / 100, 2) if express else 0.0
	discount = _num(discount or 0, "discount")
	fee = _num(delivery_fee or 0, "delivery fee")
	discount = min(discount, round(subtotal + extra, 2))
	return {"subtotal": subtotal, "express": extra, "discount": discount, "delivery_fee": fee,
	        "total": round(subtotal + extra - discount + fee, 2)}
