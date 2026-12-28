"""The portal pages run in a real browser engine: classic scripts share one global scope, so a name
declared by portal.js and again by customer.js stops the whole page (no tab, no button works).
Skipped when jinja2, playwright or Chromium are not installed."""
import json
import os

import pytest

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
jinja2 = pytest.importorskip("jinja2")
sync_api = pytest.importorskip("playwright.sync_api")

SERVICES = {
	"services": [{"name": "SVC-1", "label": "Shirt", "category": "Clothes", "method": "Per Piece", "rate": 10}],
	"brand": "LedgerX", "currency": "EGP", "delivery_fee": 0, "fulfillments": ["Branch Drop-off", "Home Pickup & Delivery"],
}
PROFILE = {"full_name": "Test", "email": "t@example.com", "phone": "", "brand": "LedgerX", "currency": "EGP", "delivery_fee": 0}
ANSWERS = {"portal_profile": PROFILE, "portal_services": SERVICES, "portal_orders": {"orders": []}}


def _page_html(name):
	with open(os.path.join(PKG, "www", name), encoding="utf-8") as fh:
		return jinja2.Template(fh.read()).render(portal_i18n={}, csrf_token="x")


def _open(browser, name):
	page = browser.new_page()
	errors = []
	page.on("pageerror", lambda e: errors.append(str(e)))

	def route(r):
		url = r.request.url
		if "/api/method/" in url:
			method = url.rsplit(".", 1)[-1]
			r.fulfill(status=200, content_type="application/json", body=json.dumps({"message": ANSWERS.get(method, {})}))
		elif "/assets/ledgerx_laundry/portal/" in url:
			rel = url.split("/assets/ledgerx_laundry/portal/")[1]
			path = os.path.join(PKG, "public", "portal", rel)
			ctype = "text/css" if rel.endswith(".css") else "application/javascript"
			r.fulfill(status=200, content_type=ctype, body=open(path, "rb").read())
		elif url.endswith("/" + name.replace(".html", "")):
			r.fulfill(status=200, content_type="text/html", body=_page_html(name))
		else:
			r.fulfill(status=204, body="")
	page.route("**/*", route)
	page.goto("http://site.test/" + name.replace(".html", ""))
	page.wait_for_timeout(600)
	return page, errors


@pytest.fixture(scope="module")
def browser():
	with sync_api.sync_playwright() as p:
		try:
			b = p.chromium.launch()
		except Exception:
			pytest.skip("Chromium is not available")
		yield b
		b.close()


def test_customer_page_scripts_load_without_errors_and_the_buttons_work(browser):
	page, errors = _open(browser, "laundry.html")
	assert errors == [], errors
	assert page.locator("#lines > *").count() == 1                  # the first piece row is drawn by the script
	page.click("#add-line")
	assert page.locator("#lines > *").count() == 2                  # "+ add piece" works
	page.click("[data-tab='orders']")
	assert page.locator("#tab-orders").is_visible()                 # "my orders" tab works
	assert not page.locator("#tab-order").is_visible()


def test_staff_page_scripts_load_without_errors(browser):
	page, errors = _open(browser, "laundry-staff.html")
	assert errors == [], errors
