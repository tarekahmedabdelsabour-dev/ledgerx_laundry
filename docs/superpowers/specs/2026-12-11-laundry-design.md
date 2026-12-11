# LedgerX Laundry: design

## Intent
A laundry and carpet-cleaning shop (counter intake, pickup from home, washing in house) knows where every piece is,
prices it correctly (per piece, per kilo, per square metre), and never loses a piece or argues about its condition.

## Goals
- One **order** per customer visit or pickup; every item becomes a **tagged piece** with its own barcode and stage.
- Stages differ for clothes and carpets; staff move a piece by typing or scanning its tag. History of who moved what and when.
- Condition notes and photos at intake (stains, damage), so a dispute has evidence.
- Pricing: per piece / per kilo / per square metre; express surcharge; discount; delivery fee. All rates typed by the owner.
- Prepaid **packages** (a number of pieces, expiry) consumed at the order, never below zero.
- **Pickup and delivery trips** with stops per order.
- Billing through a real ERPNext Sales Invoice (draft, once per order), so tax and e-invoice flow as usual.
- Daily reminders: ready pieces not collected, orders past their promised time.
- Reports: pieces by stage, ready and not collected.

## Non-goals / anti-goals
- No built-in prices, express percentages, turnaround times or collection limits (the owner sets them).
- No claim of sending SMS or WhatsApp to customers: staff see a "ready" list; messaging can come later.
- No public tracking page in v1 (it would expose customer data).
- No machine integration.

## Approaches considered
1. Order lines only (no per-piece identity): simple, but pieces cannot be tracked or disputed. Rejected.
2. **One order, one row per piece, tag per row** (chosen): tracking and evidence per piece, still one invoice.
3. Separate Piece doctype with its own form: more flexible, much heavier to use at a counter. Later if needed.

## Design
- `Laundry Service` (master): category Clothes/Carpet/Household, pricing method, rate, linked ERPNext Item for invoicing.
- `Laundry Order`: customer, source Counter/Pickup, promised time, express, items, totals, status, package use, invoice link.
- `Laundry Order Item` (child): service, description, qty, kilos, length x width, area, rate, amount, tag, stage, condition notes, photo.
- `Laundry Stage Event` (child of the order): tag, from, to, user, time.
- `Laundry Package` (master) and `Laundry Customer Package` (balance, expiry); consumed under a row lock.
- `Laundry Trip` with stops (order, address, kind pickup/delivery, status).
- `Laundry Settings`: company, default price rule inputs, ready-not-collected days (empty = no reminder), express percentage (empty = none).
- Engines (pure, tested without Frappe): pricing, stages and tags, packages.

## Left to the builder
Field names, report layouts, Arabic wording.
