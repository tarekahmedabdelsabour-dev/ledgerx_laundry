from datetime import date

import pytest

from ledgerx_laundry.engine.packages import consume, package_state
from ledgerx_laundry.engine.pricing import area, line_amount, order_totals
from ledgerx_laundry.engine.stages import FLOWS, can_move, next_tag_number, tag_code


# ---- pricing
def test_per_piece():
	assert line_amount("Per Piece", qty=3, rate=20) == 60


def test_per_kilo_uses_the_weight_not_the_piece_count():
	assert line_amount("Per Kilo", qty=5, rate=15, kilos=2.5) == 37.5
	with pytest.raises(ValueError):
		line_amount("Per Kilo", qty=5, rate=15, kilos=0)


def test_per_square_metre_multiplies_the_area_of_each_carpet():
	assert area(3, 2.5) == 7.5
	assert line_amount("Per Square Metre", qty=2, rate=40, length=3, width=2.5) == 600
	with pytest.raises(ValueError):
		line_amount("Per Square Metre", qty=1, rate=40, length=3, width=0)


def test_a_missing_or_negative_rate_is_an_error_not_a_free_service():
	for bad in (None, -1):
		with pytest.raises(ValueError):
			line_amount("Per Piece", qty=1, rate=bad)
	assert line_amount("Per Piece", qty=1, rate=0) == 0  # an explicitly free service is allowed


def test_unknown_method_is_an_error():
	with pytest.raises(ValueError):
		line_amount("By Magic", qty=1, rate=1)


def test_totals_with_express_discount_and_delivery():
	t = order_totals([100, 50], express=True, express_pct=20, discount=10, delivery_fee=15)
	assert t == {"subtotal": 150, "express": 30, "discount": 10, "delivery_fee": 15, "total": 185}


def test_express_without_a_percentage_adds_nothing_and_discount_cannot_exceed_the_bill():
	t = order_totals([100], express=True, express_pct=None, discount=500, delivery_fee=0)
	assert t["express"] == 0 and t["discount"] == 100 and t["total"] == 0


def test_negative_inputs_are_refused():
	with pytest.raises(ValueError):
		order_totals([10], express=False, express_pct=0, discount=-1, delivery_fee=0)
	with pytest.raises(ValueError):
		order_totals([10], express=False, express_pct=0, discount=0, delivery_fee=-5)


# ---- stages and tags
def test_clothes_move_forward_one_step_or_skip_optional_steps():
	assert can_move("Clothes", "Received", "Washing")  # sorting is optional
	assert can_move("Clothes", "Washing", "Drying")
	assert can_move("Clothes", "Drying", "Ready")  # ironing and quality check optional
	assert not can_move("Clothes", "Received", "Ready")  # washing cannot be skipped
	assert not can_move("Clothes", "Ready", "Received")


def test_delivered_is_final_and_problem_is_reachable_and_recoverable():
	assert not can_move("Clothes", "Delivered", "Ready")
	assert can_move("Clothes", "Washing", "Problem")
	assert can_move("Clothes", "Problem", "Washing")
	assert not can_move("Clothes", "Delivered", "Problem")
	assert not can_move("Clothes", "Problem", "Delivered")  # a problem piece must be resolved first


def test_rewash_is_allowed_from_quality_check_or_ready_only():
	assert can_move("Clothes", "Quality Check", "Washing")
	assert can_move("Clothes", "Ready", "Washing")
	assert not can_move("Clothes", "Ironing", "Washing")


def test_carpets_have_their_own_flow():
	assert "Finishing" in FLOWS["Carpet"] and "Ironing" not in FLOWS["Carpet"]
	assert can_move("Carpet", "Drying", "Ready")
	assert not can_move("Carpet", "Washing", "Ironing")


def test_unknown_category_or_stage_is_never_movable():
	assert not can_move("Boats", "Received", "Washing")
	assert not can_move("Clothes", "Nowhere", "Washing")


def test_tags_are_sequential_and_never_reused_after_a_row_is_removed():
	assert tag_code("LO-2026-00001", 1) == "LO-2026-00001-01"
	assert next_tag_number([]) == 1
	assert next_tag_number(["LO-1-01", "LO-1-02", "LO-1-04"]) == 5  # 03 was removed: not reused
	assert next_tag_number(["junk"]) == 1


# ---- packages
def test_consume_never_goes_below_zero():
	assert consume(10, 3) == 7
	assert consume(3, 3) == 0
	with pytest.raises(ValueError):
		consume(2, 3)
	with pytest.raises(ValueError):
		consume(5, 0)


def test_package_state_by_expiry_and_balance():
	t = date(2026, 12, 11)
	assert package_state(5, date(2026, 12, 11), t) == "Active"  # valid through its last day
	assert package_state(5, date(2026, 12, 10), t) == "Expired"
	assert package_state(0, date(2027, 1, 1), t) == "Used Up"
	assert package_state(5, None, t) == "Active"


# ---- order status, invoice lines, package delta, invoice lock
from ledgerx_laundry.engine.orders import invoice_lines, locked_changes, order_status, package_delta  # noqa: E402


def test_order_status_follows_its_pieces():
	assert order_status([], False) == "Draft"
	assert order_status(["Received", "Received"], False) == "Received"
	assert order_status(["Received", "Washing"], False) == "In Progress"
	assert order_status(["Ready", "Ready"], False) == "Ready"
	assert order_status(["Ready", "Delivered"], False) == "Ready"  # not all collected yet
	assert order_status(["Delivered", "Delivered"], False) == "Delivered"
	assert order_status(["Washing", "Problem"], False) == "Has Problem"
	assert order_status(["Washing"], True) == "Cancelled"


def test_invoice_lines_use_the_unit_that_was_priced_and_skip_package_pieces():
	rows = [
		{"item": "Shirt", "method": "Per Piece", "qty": 3, "rate": 20, "kilos": None, "area": None, "from_package": 0, "tags": ["A-01", "A-02", "A-03"]},
		{"item": "Wash", "method": "Per Kilo", "qty": 4, "rate": 15, "kilos": 2.5, "area": None, "from_package": 0, "tags": ["A-04"]},
		{"item": "Carpet", "method": "Per Square Metre", "qty": 2, "rate": 40, "kilos": None, "area": 7.5, "from_package": 0, "tags": ["A-05", "A-06"]},
		{"item": "Suit", "method": "Per Piece", "qty": 1, "rate": 90, "kilos": None, "area": None, "from_package": 1, "tags": ["A-07"]},
	]
	lines = invoice_lines(rows)
	assert [(l["item_code"], l["qty"], l["rate"]) for l in lines] == [("Shirt", 3, 20), ("Wash", 2.5, 15), ("Carpet", 15, 40)]
	assert "A-05" in lines[2]["description"]


def test_invoice_lines_refuse_a_service_without_an_item():
	with pytest.raises(ValueError):
		invoice_lines([{"item": None, "method": "Per Piece", "qty": 1, "rate": 5, "from_package": 0, "tags": []}])


def test_package_delta_charges_or_refunds_only_the_difference():
	assert package_delta(5, 0) == 5
	assert package_delta(5, 5) == 0
	assert package_delta(3, 5) == -2
	assert package_delta(0, 4) == -4


def test_invoiced_order_refuses_any_price_changing_edit():
	old = {"rows": [("Shirt", 3, 20.0, 0, 0, 0, 0)], "discount": 0, "delivery_fee": 0, "express": 0}
	assert locked_changes(old, old) == []
	assert locked_changes(old, {**old, "rows": [("Shirt", 4, 20.0, 0, 0, 0, 0)]})
	assert locked_changes(old, {**old, "discount": 5})
	assert locked_changes(old, {**old, "rows": []})


from ledgerx_laundry.engine.orders import trip_status  # noqa: E402


def test_trip_status_follows_its_stops():
	assert trip_status([]) == "Planned"
	assert trip_status(["Pending", "Pending"]) == "Planned"
	assert trip_status(["Done", "Pending"]) == "In Progress"
	assert trip_status(["Done", "Failed"]) == "Done"
	assert trip_status(["Failed", "Failed"]) == "Done"


from ledgerx_laundry.engine.orders import package_changes  # noqa: E402


def test_package_changes_cover_every_switch():
	assert package_changes(None, 0, "A", 3) == [("A", 3)]
	assert package_changes("A", 3, "A", 3) == []
	assert package_changes("A", 3, "A", 5) == [("A", 2)]
	assert package_changes("A", 3, "A", 0) == [("A", -3)]
	assert package_changes("A", 3, None, 0) == [("A", -3)]
	assert package_changes("A", 3, "B", 3) == [("A", -3), ("B", 3)]
	assert package_changes("A", 0, "B", 2) == [("B", 2)]


def test_a_piece_in_problem_goes_back_to_the_start_of_washing_not_to_the_end():
	from ledgerx_laundry.engine.stages import can_move

	assert can_move("Clothes", "Problem", "Washing")
	assert can_move("Clothes", "Problem", "Received")
	assert not can_move("Clothes", "Problem", "Ready")
	assert not can_move("Clothes", "Problem", "Quality Check")
	assert not can_move("Clothes", "Problem", "Delivered")


from ledgerx_laundry.utils.links import LINKABLE, customer_name_from_crm, raven_channel_name  # noqa: E402


def test_crm_customer_name_prefers_the_organization_then_the_contact():
	assert customer_name_from_crm({"organization": " Nile Hotel "}) == "Nile Hotel"
	assert customer_name_from_crm({"lead_name": "Sara Ali"}) == "Sara Ali"
	assert customer_name_from_crm({"first_name": "Sara", "last_name": "Ali"}) == "Sara Ali"
	assert customer_name_from_crm({}) is None


def test_chat_room_name_is_a_safe_slug():
	assert raven_channel_name("LO-2026-00001") == "lo-2026-00001"


def test_only_known_documents_can_be_linked_to_an_order():
	assert "Sales Invoice" in LINKABLE and "Guest Folio" in LINKABLE and "Laundry Order" not in LINKABLE


# ---- customer portal and handover codes
from ledgerx_laundry.engine import handovers, portal  # noqa: E402


def test_handover_codes_are_four_random_digits():
	assert handovers.new_code(lambda n: 0) == "1000"
	assert handovers.new_code(lambda n: 8999) == "9999"
	for n in (1, 500, 8998):
		code = handovers.new_code(lambda bound, value=n: value)
		assert len(code) == 4 and code.isdigit() and int(code) == 1000 + n
	with pytest.raises(ValueError):
		handovers.new_code(lambda n: 9000)
	with pytest.raises(ValueError):
		handovers.new_code(lambda n: -1)


def test_handover_code_matches_digits_including_arabic_keyboards():
	assert handovers.normalize_code("١٢٣٤") == "1234"
	assert handovers.normalize_code(" 12-34 ") == "1234"
	assert handovers.code_matches("١٢٣٤", "1234")
	assert handovers.code_matches("12 34", "1234")
	assert not handovers.code_matches("1235", "1234")
	assert not handovers.code_matches("1234", "123")  # a stored code must be complete
	assert not handovers.code_matches("", "1234")


def test_a_stop_can_be_completed_only_in_the_right_order_state():
	assert handovers.stop_blocker("Pickup", "Pending", "Received") is None
	assert handovers.stop_blocker("Pickup", "Pending", "In Progress") is None
	assert handovers.stop_blocker("Pickup", "Pending", "Ready") is None
	assert handovers.stop_blocker("Pickup", "Pending", "Received", cancelled=True) == "cancelled"
	assert handovers.stop_blocker("Pickup", "Pending", "Received", picked_up=True) == "already_picked"
	assert handovers.stop_blocker("Pickup", "Done", "Received") == "already_closed"
	assert handovers.stop_blocker("Pickup", "Failed", "Received") == "already_closed"
	assert handovers.stop_blocker("Pickup", "Pending", "Delivered") == "closed"
	assert handovers.stop_blocker("Delivery", "Pending", "Ready") is None
	assert handovers.stop_blocker("Delivery", "Pending", "Ready", cancelled=True) == "cancelled"
	assert handovers.stop_blocker("Delivery", "Pending", "Received") == "not_ready"
	assert handovers.stop_blocker("Delivery", "Pending", "Delivered") == "already_delivered"
	assert handovers.stop_blocker("Delivery", "Failed", "Ready") == "already_closed"
	assert handovers.stop_blocker("Tea", "Pending", "Ready") == "unknown_kind"


def test_failing_a_stop_needs_it_open_and_lets_staff_clear_a_cancelled_order():
	assert handovers.fail_blocker("Delivery", "Pending") is None
	assert handovers.fail_blocker("Pickup", "Pending") is None
	assert handovers.fail_blocker("Pickup", "Pending", picked_up=True) == "already_picked"
	assert handovers.fail_blocker("Pickup", "Done") == "already_closed"
	assert handovers.fail_blocker("Delivery", "Failed") == "already_closed"


def test_wrong_codes_lock_the_handover_after_five_tries():
	state = {}
	now = 1000.0
	for _ in range(handovers.MAX_ATTEMPTS - 1):
		state = handovers.record_failure(state, now)
		assert handovers.throttled_for(state, now) == 0
	state = handovers.record_failure(state, now)
	assert handovers.throttled_for(state, now) > 0
	assert handovers.throttled_for(state, now + handovers.LOCK_SECONDS - 1) > 0
	assert handovers.throttled_for(state, now + handovers.LOCK_SECONDS + 1) == 0
	# another wrong code while locked keeps the lock
	locked = handovers.record_failure(state, now + 5)
	assert locked == state and handovers.throttled_for(state, now + 10) > 0
	# after the lock expires the count starts again
	# the count is cumulative: an expired lock does not give the guesser a clean slate
	after = handovers.record_failure(state, now + handovers.LOCK_SECONDS + 1)
	assert after["fails"] == handovers.MAX_ATTEMPTS + 1 and after["until"] == 0
	assert handovers.throttled_for({}, now) == 0
	assert handovers.throttled_for({"until": "junk", "fails": "junk"}, now) == 0


SERVICES = {
	"shirt": {"category": "Clothes", "pricing_method": "Per Piece", "rate": 25.0},
	"wash": {"category": "Clothes", "pricing_method": "Per Kilo", "rate": 15.5},
	"carpet": {"category": "Carpet", "pricing_method": "Per Square Metre", "rate": 40.0},
}


def test_a_portal_quote_prices_every_line_from_the_service_master_only():
	q = portal.quote(
		[
			{"service": "shirt", "qty": 3, "rate": 0.01},  # a typed price is ignored
			{"service": "wash", "qty": 1, "kilos": 2.5},
			{"service": "carpet", "qty": 2, "length": 3, "width": 2.5, "description": "<b>Living room</b>"},
		],
		SERVICES, "Branch Drop-off", 20,
	)
	assert [r["amount"] for r in q["rows"]] == [75.0, 38.75, 600.0]
	assert [r["rate"] for r in q["rows"]] == [25.0, 15.5, 40.0]
	assert q["rows"][2]["area"] == 7.5
	assert q["rows"][2]["description"] == "Living room"
	assert q["subtotal"] == 713.75 and q["delivery_fee"] == 0.0 and q["total"] == 713.75
	assert q["fulfillment"] == "Branch Drop-off"


def test_delivery_fee_is_charged_only_for_home_pickup_and_delivery():
	lines = [{"service": "shirt", "qty": 2}]
	home = portal.quote(lines, SERVICES, portal.HOME, 20)
	assert home["subtotal"] == 50.0 and home["delivery_fee"] == 20.0 and home["total"] == 70.0
	assert portal.quote(lines, SERVICES, portal.HOME, 0)["delivery_fee"] == 0.0
	assert portal.quote(lines, SERVICES, portal.HOME, -5)["delivery_fee"] == 0.0
	assert portal.source_for(portal.HOME) == "Pickup" and portal.source_for("Branch Drop-off") == "Counter"
	assert portal.is_home(portal.HOME) and not portal.is_home("Branch Drop-off")


def test_a_portal_quote_refuses_missing_or_nonsense_lines():
	for bad in (
		[],
		[{"service": "unknown", "qty": 1}],
		[{"service": "shirt", "qty": 0}],
		[{"service": "shirt", "qty": "abc"}],
		[{"service": "wash", "qty": 1}],
		[{"service": "carpet", "qty": 1, "length": 3}],
		[{"service": "shirt", "qty": 1}] * (portal.MAX_LINES + 1),
		"not a list",
	):
		with pytest.raises(ValueError):
			portal.quote(bad, SERVICES, "Branch Drop-off")
	with pytest.raises(ValueError):
		portal.quote([{"service": "shirt", "qty": 1}], SERVICES, "Teleport")
	with pytest.raises(ValueError):
		portal.quote([{"service": "shirt", "qty": 1}], {"shirt": {"pricing_method": "Per Piece", "rate": -1}}, "Branch Drop-off")
	with pytest.raises(ValueError):
		portal.quote([{"service": "shirt", "qty": 1}], {"shirt": {"pricing_method": "By Magic", "rate": 1}}, "Branch Drop-off")


def test_portal_text_and_phone_are_cleaned_and_arabic_digits_work():
	assert portal.clean_text("  <b>Stain</b>\n on\r\ncollar  ") == "Stain on collar"
	assert portal.clean_text("x" * 200, 20) == "x" * 20
	assert portal.clean_phone("٠١٠٠١٢٣٤٥٦٧") == "01001234567"
	assert portal.clean_phone("+20 100 123 4567") == "+20 100 123 4567"
	for bad in ("", "123", "phone", "1" * 16):
		with pytest.raises(ValueError):
			portal.clean_phone(bad)


def test_handover_codes_are_shown_to_the_customer_only_when_they_are_needed():
	assert portal.reveal("Branch Drop-off", "Ready") == {"pickup_code": False, "delivery_code": False}
	assert portal.reveal(portal.HOME, "Received") == {"pickup_code": True, "delivery_code": False}
	assert portal.reveal(portal.HOME, "In Progress") == {"pickup_code": True, "delivery_code": False}
	assert portal.reveal(portal.HOME, "Received", picked_up=True) == {"pickup_code": False, "delivery_code": False}
	assert portal.reveal(portal.HOME, "Ready", picked_up=True) == {"pickup_code": False, "delivery_code": True}
	assert portal.reveal(portal.HOME, "Ready") == {"pickup_code": True, "delivery_code": True}
	assert portal.reveal(portal.HOME, "Delivered") == {"pickup_code": False, "delivery_code": False}
	assert portal.reveal(portal.HOME, "Cancelled") == {"pickup_code": False, "delivery_code": False}
	assert portal.reveal(portal.HOME, "Ready", cancelled=True) == {"pickup_code": False, "delivery_code": False}


def test_a_customer_can_cancel_only_an_unstarted_portal_order():
	assert portal.can_cancel("Portal", False, False, ["Received", "Received"])
	assert not portal.can_cancel("Desk", False, False, ["Received"])
	assert not portal.can_cancel("Portal", True, False, ["Received"])
	assert not portal.can_cancel("Portal", False, True, ["Received"])
	assert not portal.can_cancel("Portal", False, False, ["Received", "Washing"])
	assert not portal.can_cancel("Portal", False, False, ["Received"], picked_up=True)
	assert not portal.can_cancel("Portal", False, False, [])


# ---- review round: handover code rules
def test_a_digit_from_another_script_is_not_a_crash_and_never_a_match():
	assert handovers.normalize_code("\u0967\u0968\u0969\u096a") == ""  # Devanagari 1234
	assert handovers.normalize_code("\u00b9\u00b2\u00b3") == ""  # superscripts
	assert handovers.code_matches("\u0967\u0968\u0969\u096a", "1234") is False
	assert handovers.code_matches("\u0661\u0662\u0663\u0664", "1234") is True  # Arabic-Indic still works


def test_wrong_codes_escalate_to_a_day_long_lock_and_are_never_forgotten_by_waiting():
	state, now = {}, 1000.0
	locks = 0
	for i in range(handovers.LONG_LOCK_AFTER):
		state = handovers.record_failure(state, now)
		if state["until"] > now:
			locks += 1
			now = state["until"] + 1  # wait the lock out, then keep guessing
	assert state["fails"] == handovers.LONG_LOCK_AFTER
	assert state["until"] - (now - 1) == 0 or handovers.throttled_for(state, now - 1) >= handovers.LONG_LOCK_SECONDS - 5
	assert handovers.LONG_LOCK_SECONDS >= 12 * 3600 and locks >= 3


# ---- review round: portal pricing bounds
PRICE_BOUNDS_SERVICES = {
	"Shirt": {"pricing_method": "Per Piece", "rate": 10, "category": "Clothes"},
	"Wash": {"pricing_method": "Per Kilo", "rate": 5, "category": "Clothes"},
	"Rug": {"pricing_method": "Per Square Metre", "rate": 20, "category": "Carpet"},
}


def _bad_line(line):
	try:
		portal.normalize_line(line, PRICE_BOUNDS_SERVICES)
	except ValueError:
		return True
	return False


def test_portal_lines_reject_free_fractional_and_absurd_quantities():
	assert _bad_line({"service": "Shirt", "qty": 0.0001})  # would price at 0.00
	assert _bad_line({"service": "Shirt", "qty": 2.5})  # pieces are counted whole
	assert _bad_line({"service": "Shirt", "qty": 1e300})
	assert _bad_line({"service": "Shirt", "qty": 10001})
	assert _bad_line({"service": "Wash", "qty": 1, "kilos": 0.00001})  # rounds to 0.00
	assert _bad_line({"service": "Wash", "qty": 1, "kilos": 1e9})
	assert _bad_line({"service": "Rug", "qty": 1, "length": 1e6, "width": 1e6})
	assert not _bad_line({"service": "Shirt", "qty": 3})
	assert not _bad_line({"service": "Wash", "qty": 1, "kilos": 4.5})
	assert not _bad_line({"service": "Rug", "qty": 1, "length": 3, "width": 2})
