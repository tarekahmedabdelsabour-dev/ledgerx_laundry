from ledgerx_laundry.install import ensure_modules


def execute():
	"""Runs before the doctype sync so the module exists when its files are imported."""
	ensure_modules()
