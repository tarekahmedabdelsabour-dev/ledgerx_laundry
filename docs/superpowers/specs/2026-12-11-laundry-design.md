# LedgerX Laundry: design

## Intent
A laundry and carpet-cleaning shop (counter intake, pickup from home, washing in house) knows where every piece is,
prices it correctly (per piece, per kilo, per square metre), never loses a piece or argues about its condition,
lets customers place and follow their own orders, and gives delivery staff a verifiable handover process.

## Goals
- One **order** per customer visit or pickup; every item becomes a **tagged piece** with its own barcode and stage.
- Stages differ for clothes and carpets; staff move a piece by typing or scanning its tag. History of who moved what and when.
- Condition notes and photos at intake (stains, damage), so a dispute has evidence.
- Pricing: per piece / per kilo / per square metre; express surcharge; discount; delivery fee. All rates typed by the owner.
- Prepaid **packages** (a number of pieces, expiry) consumed at the order, never below zero.
- **Pickup and delivery trips** with stops per order.
- **Customer portal** (`/laundry`): signed-in website customers see enabled services, get a server-priced quote, place a branch drop-off or home pickup & delivery order, follow their own orders, and cancel an unstarted portal order.
- **Staff portal** (`/laundry-staff`): drivers see only their own trips and managers see all; every pickup/delivery stop is confirmed with the customer's 4-digit handover code, or by a manager override with a recorded reason; proof photo and note are optional; a stop can be marked as failed with a reason.
- **Laundry Handover** record for every finished trip stop: order, trip, stop, customer, kind, result, time, who handed over, recipient, verifier, proof photo and note.
- Billing through a real ERPNext Sales Invoice (draft, once per order), so tax and e-invoice flow as usual.
- Daily reminders: ready pieces not collected, orders past their promised time.
- Reports: pieces by stage, ready and not collected.

## Non-goals / anti-goals
- No built-in prices, express percentages, turnaround times, delivery fees or collection limits (the owner sets them).
- No claim of sending SMS or WhatsApp to customers: staff see a "ready" list; messaging can come later.
- No guest or anonymous order tracking: both portals require a login, and a customer only reaches their own linked orders.
- No machine integration.

## Approaches considered
1. Order lines only (no per-piece identity): simple, but pieces cannot be tracked or disputed. Rejected.
2. **One order, one row per piece, tag per row** (chosen): tracking and evidence per piece, still one invoice.
3. Separate Piece doctype with its own form: more flexible, much heavier to use at a counter. Later if needed.

## Design
- `Laundry Service` (master): category Clothes/Carpet/Household, pricing method, rate, linked ERPNext Item for invoicing.
- `Laundry Order`: customer, contact phone, source Counter/Pickup, channel Desk/Portal, fulfillment Branch Drop-off/Home Pickup & Delivery, promised time, express, items, totals, status, pickup/delivery addresses, pickup and delivery timestamps, encrypted pickup/delivery handover codes (`Password`, hidden), package use, invoice link.
- `Laundry Order Item` (child): service, description, qty, kilos, length x width, area, rate, amount, tag, stage, condition notes, photo.
- `Laundry Stage Event` (child of the order): tag, from, to, user, time.
- `Laundry Package` (master) and `Laundry Customer Package` (balance, expiry); consumed under a row lock.
- `Laundry Trip` with `Laundry Trip Stop` rows (order, address, kind pickup/delivery, status Pending/Done/Failed, recipient name, `verified_by` Handover Code / Manager Override / Back Office, proof photo, note). A done delivery hands the order's ready pieces to `Delivered`.
- `Laundry Handover`: written by the server when a stop finishes; readable but not typed by people.
- `Laundry Settings`: company, billing items, express percentage, delivery fee, ready-not-collected days, plus Customer Portal controls (enabled, auto-create customer for new Website Users, brand name, home pickup & delivery fee; empty or 0 = no fee).
- Engines (pure, tested without Frappe): pricing, stages and tags, packages, orders, customer-portal rules (fulfillment, cleaning, quote only from the service master, code reveal and cancel rules) and handover rules (4-digit code generation and matching with Arabic digits, stop blockers, failure throttling).
- Portal endpoints (`ledgerx_laundry/portal.py`): POST-only whitelisted methods for the customer page and the staff page. Customer identity comes from the Customer's Portal Users table, then Contact links; a new Website User can get a Customer automatically when enabled. Staff access is role-gated and every trip write goes through the existing Laundry Trip permission hooks. Handover codes are generated and checked on the server and never returned by a staff endpoint.
- Pages: standalone Arabic RTL templates `www/laundry.html` + `www/laundry.py` and `www/laundry-staff.html` + `www/laundry_staff.py` with assets under `public/portal/`. Guests are redirected to `/login`, the CSRF token is injected via `<!-- csrf_token -->`, and Arabic strings are injected from the app translations.

## Left to the builder
Field names, report layouts, Arabic wording.
