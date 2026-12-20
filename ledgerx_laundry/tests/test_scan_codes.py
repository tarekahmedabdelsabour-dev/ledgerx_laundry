from ledgerx_laundry.engine.scan_codes import parse


def test_piece_tag_and_order_name():
	assert parse("LO-2026-00001-01") == ("tag", "LO-2026-00001-01")
	assert parse(" lo-2026-00001-12 ") == ("tag", "LO-2026-00001-12")
	assert parse("LO-2026-00001") == ("order", "LO-2026-00001")


def test_other_codes_are_not_ours():
	for code in ("", None, "6221234567890", "TSH-2026-00001", "LO-2026-1-1", "LO-2026-00001-1", "XLO-2026-00001-01"):
		assert parse(code) is None
