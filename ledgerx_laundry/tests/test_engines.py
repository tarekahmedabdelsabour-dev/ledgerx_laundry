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
