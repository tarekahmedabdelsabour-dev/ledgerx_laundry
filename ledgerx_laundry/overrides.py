"""Shows the laundry records in the "Connections" panel of the ERPNext records they point at."""


def _group(data, label, items, fields=None):
	from frappe import _

	data = data or {}
	data.setdefault("transactions", [])
	if items:
		data["transactions"].append({"label": _(label), "items": items})
	if fields:
		data.setdefault("non_standard_fieldnames", {}).update(fields)
	return data


def customer(data=None):
	return _group(data, "Laundry", ["Laundry Order", "Laundry Customer Package"])


def sales_invoice(data=None):
	return _group(data, "Laundry", ["Laundry Order", "Laundry Customer Package"],
		{"Laundry Order": "sales_invoice", "Laundry Customer Package": "sales_invoice"})
