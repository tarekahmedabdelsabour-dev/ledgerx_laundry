"""Links between a laundry order and other documents and apps (pure)."""
import re

# documents an order may point at: ERPNext sales documents and the guest or tenant it serves in another LedgerX module
LINKABLE = ("Sales Order", "Delivery Note", "Sales Invoice", "Payment Entry", "Guest Folio", "Reservation", "Mall Tenant")


def customer_name_from_crm(row):
	org = (row.get("organization") or "").strip()
	if org:
		return org
	name = (row.get("lead_name") or "").strip() or " ".join(p for p in ((row.get("first_name") or "").strip(), (row.get("last_name") or "").strip()) if p)
	return name or None


def raven_channel_name(order):
	return re.sub(r"[^a-z0-9_]+", "-", str(order).lower()).strip("-")
