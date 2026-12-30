"""Laundry records show up in the 'Connections' panel of the customer and the invoice. No Frappe needed: `frappe._` is stubbed."""
import ast
import importlib
import os
import sys
import types

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _overrides():
	sys.modules.setdefault("frappe", types.SimpleNamespace(_=lambda s: s))
	sys.modules["frappe"]._ = lambda s: s
	return importlib.import_module("ledgerx_laundry.overrides")


def _hooks():
	tree = ast.parse(open(os.path.join(PKG, "hooks.py"), encoding="utf-8").read())
	for n in tree.body:
		if isinstance(n, ast.Assign) and n.targets[0].id == "override_doctype_dashboards":
			return ast.literal_eval(n.value)
	return {}


def test_every_hooked_override_exists():
	o = _overrides()
	hooks = _hooks()
	assert set(hooks) == {"Customer", "Sales Invoice"}
	for path in hooks.values():
		assert callable(getattr(o, path.rsplit(".", 1)[1])), path


def test_customer_shows_orders_and_packages():
	c = _overrides().customer({})
	assert {"label": "Laundry", "items": ["Laundry Order", "Laundry Customer Package"]} in c["transactions"]


def test_invoice_shows_what_was_billed_through_it_and_keeps_erpnexts_own_entries():
	data = {"fieldname": "customer", "non_standard_fieldnames": {"Delivery Note": "customer"}, "transactions": [{"label": "Reference", "items": ["Sales Order"]}]}
	out = _overrides().sales_invoice(data)
	assert out["non_standard_fieldnames"] == {"Delivery Note": "customer", "Laundry Order": "sales_invoice", "Laundry Customer Package": "sales_invoice"}
	assert out["transactions"][0] == {"label": "Reference", "items": ["Sales Order"]}
	assert out["fieldname"] == "customer"
