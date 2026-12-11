# ledgerx_laundry

Laundry for clothes and carpets on ERPNext: one tagged piece per order row with stages, per-piece / per-kilo / per-m² pricing, prepaid packages, pickup and delivery trips, draft Sales Invoices, daily reminders and two reports. Arabic guide: `docs/GUIDE_AR.md`.

Install (the folder under `apps/` must be named `ledgerx_laundry`):

    cd ~/frappe-bench-v16/apps && git clone https://github.com/tarekahmedabdelsabour-dev/ledgerx_laundry
    cd ~/frappe-bench-v16 && ./env/bin/pip install -e apps/ledgerx_laundry
    bench --site mysite.localhost install-app ledgerx_laundry
    bench --site mysite.localhost migrate

No price, express percentage or turnaround time ships with the app; the owner types them.
