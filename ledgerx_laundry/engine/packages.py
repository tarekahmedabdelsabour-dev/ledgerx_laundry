"""Prepaid packages (pure)."""


def consume(remaining, pieces):
	pieces = int(pieces)
	if pieces <= 0:
		raise ValueError("pieces must be more than zero")
	if int(remaining) < pieces:
		raise ValueError("the package does not have enough pieces left")
	return int(remaining) - pieces


def package_state(remaining, expiry, today):
	if int(remaining) <= 0:
		return "Used Up"
	if expiry is not None and expiry < today:
		return "Expired"
	return "Active"
