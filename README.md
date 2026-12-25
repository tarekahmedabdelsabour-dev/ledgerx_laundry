# ledgerx_laundry

Laundry for clothes and carpets on ERPNext: one tagged piece per order row with stages, per-piece / per-kilo / per-m² pricing, prepaid packages, pickup and delivery trips, a customer ordering and tracking portal, a driver/manager handover portal with code-verified handovers, draft Sales Invoices, daily reminders and two reports. Arabic guide: `docs/GUIDE_AR.md`.

Install (the folder under `apps/` must be named `ledgerx_laundry`):

    cd ~/frappe-bench-v16/apps && git clone https://github.com/tarekahmedabdelsabour-dev/ledgerx_laundry
    cd ~/frappe-bench-v16 && ./env/bin/pip install -e apps/ledgerx_laundry
    bench --site mysite.localhost install-app ledgerx_laundry
    bench --site mysite.localhost migrate

## Customer and staff portals

- `/laundry` — Arabic RTL customer portal for signed-in website users: choose enabled services, see the server-priced quote, place an order (branch drop-off or home pickup & delivery), track own orders, see the handover codes when relevant and cancel while every piece is still `Received`.
- `/laundry-staff` — mobile-first Arabic RTL portal for laundry drivers and managers: see assigned trips, open a trip, confirm a pickup or delivery stop with the customer's 4-digit code (or a manager override with a reason), attach a proof photo, and mark a stop as failed with a reason.

Both pages require a login and redirect guests to `/login`. Prices, discounts, fees, channel and handover codes are owned by the server. The portal brand name and the home pickup & delivery fee come from **Laundry Settings → Customer Portal**. Every finished stop leaves a **Laundry Handover** record.

No price, express percentage or turnaround time ships with the app; the owner types them.
