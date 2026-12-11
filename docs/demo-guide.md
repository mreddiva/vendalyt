# Vendalyt — Professor demo (approximately 10 minutes)

## Before the demo

1. Open a terminal at the project root and run `python3 run.py`.
2. Wait for “Vendalyt is ready”, then open http://127.0.0.1:5173.
3. If you want prepared examples, run this once in another terminal:
   `backend/.venv/bin/flask --app backend.app:create_app demo-data`.
4. Keep backend/models.py, backend/routes/items.py, backend/routes/sales.py,
   backend/routes/reports.py, frontend/src/pages/Inventory.jsx, and
   frontend/src/components/ReportFilters.jsx ready in the editor.
5. Use a fresh item name for the live demonstration. Do not rerun seeds between
   demonstrations unless you deliberately want missing demo items recreated.

## 0–2 minutes: explain the data model and dashboard

Show the four tables in models.py. Explain that primary keys identify records,
category/platform foreign keys link records, and sales.item_id is unique so one
item cannot be sold twice. Status comes from sale existence. Foreign keys use
RESTRICT: deleting an item cannot silently delete its financial history.

Show the dashboard. Revenue/profit include sales only. Unsold inventory is an
asset at purchase cost, not a realized loss. Explain that all values come from
Flask endpoints and PostgreSQL aggregates, not hardcoded React totals.

## 2–4 minutes: inventory CRUD and dynamic choices

Navigate to Inventory & Sales. Add “Professor demo sneakers”: purchase $100,
purchase date 2026-11-01, category Sneakers, condition Used - good. Reload the
page to demonstrate persistence. Edit its name/condition and save.

Point to ItemForm's mapped category options and GET /api/categories in lookups.py.
The database supplies the choices. Show validate_item and commit in items.py.
SQLAlchemy binds values rather than concatenating user input into SQL strings.

## 4–6 minutes: sale and financial calculations

Click Sell for the item. Choose a platform whose displayed illustrative default
is 10.00%; enter sale price $160, shipping $10, date 2026-11-02. Save.

Explain: fee = $16; net = $160 − $100 − $16 − $10 = $34; margin = 21.25%.
Show the saved fee in sales.py and the Decimal calculation in finance.py.
Changing the platform default later does not rewrite this saved percentage.

## 6–9 minutes: required before/after report demonstration

1. Open Analytics and show the item's $34 profit row.
2. Filter by its platform, category, and start/end date 2026-11-02; Apply.
3. Point to the SQLAlchemy WHERE filters and SUM expressions in reports.py.
4. Return to Inventory & Sales, edit its sale price to $200, and Save sale.
5. Return to Analytics and apply the same filters again.
6. Show $70 profit: $200 − $100 − $20 − $10. Margin is now 35.00%.
7. Explain that a new PostgreSQL query produced the updated report.
8. Reset filters to show all sales. Dashboard refresh/navigation also shows
   updated aggregates. A future date filter demonstrates the empty state.

Report totals may include other matching sales; the demonstrated row must show
$34 before and $70 afterward. Sample platform percentages are course examples,
not claims about a marketplace's current commercial fee policy.

## 9–10 minutes: deletion and rubric recap

Delete the demonstrated sale with confirmation. The item becomes Unsold and
its sale disappears from Analytics. Delete that now-unsold item with confirmation.
All changes persist without manual SQL edits.

Review: normalized tables/constraints; inventory and sales insert/update/delete;
combined SQL reporting filters and live before/after query results; categories
and platforms populated dynamically. Stop the application with Ctrl+C when done.

## Interview questions to practice

- Why PostgreSQL NUMERIC and Python Decimal? Exact decimal amounts avoid binary
  floating-point financial errors; fees round once per sale before totals sum.
- Why snapshot fees? Historical sales must not change when a lookup default does.
- Why derive status? A stored sold flag could disagree with the sales table.
- Why both API validation and database constraints? Helpful errors at the API;
  constraints protect integrity even if the API is bypassed or requests race.
- Why RESTRICT instead of cascade? Financial history should require explicit
  deletion rather than disappearing as a side effect of deleting inventory.
- What does commit do? Flush pending ORM writes and make the PostgreSQL
  transaction durable. A failed write needs rollback before session reuse.
- Why refresh after mutations? The server/database remain authoritative; later
  reports always query stored rows instead of reusing frontend sample totals.
- Why is average margin different from overall margin? Average gives every sale
  equal weight; overall divides all profit by all revenue.
- What changes if purchase cost/category is edited? Reports use current item
  fields; only fee percentage is explicitly snapshotted by this schema.
- Where is Stage 3 evidence? See `STAGE3_NOTES.md` and the four separate Stage 3
  walkthroughs for injection, indexes, transactions, and integration results.


## Stage 3 demonstration outline (8–9 minutes)

This is a separate Stage 3 outline; the earlier workflow demonstrates Stage 2.
Prepare with `python3 run.py`, open http://127.0.0.1:5173, and keep the source and
`STAGE3_NOTES.md` available. Use your own test item and delete its sale before
its item when finished. Do not reset the existing database.

1. **0:00–1:00 — Application:** show inventory CRUD and a filtered Analytics report.
   Explain that category/platform choices and results come from PostgreSQL.
2. **1:00–3:00 — Injection:** open item/sale ORM writes and report conditions.
   Explain bound values, typed validation, and the security tests. Distinguish
   parameter binding from Psycopg server preparation after repeated execution.
3. **3:00–5:00 — Indexes:** show the three declarations and SQL installation file.
   Explain platform equality before sale-date range, the standalone date index,
   and write/storage costs. Show the recorded actual plans in the Phase 2 notes:
   the tiny dataset does not use the new indexes; do not claim a speedup.
4. **5:00–7:00 — Transactions:** show commit and rollback handlers, then the
   four transaction test results. Explain the 100 → 120 READ COMMITTED schedule
   and two competing sales: observed blocking, one commit, one 409/rollback.
   Contrast PostgreSQL MVCC with textbook strict 2PL and explain the unique key.
5. **7:00–8:00 — AI disclosure:** explain your own backend/database work and
   chosen indexes/isolation approaches, and Codex implementation/integration
   assistance. Use the confirmed disclosure in STAGE3_NOTES section D.
6. **8:00–9:00 — Verification/limits:** show 37 passing backend tests and browser
   evidence, note separate report snapshots under concurrent writes and the
   small-dataset index limitation, then finish. No deployment is required.

Before recording, rehearse explaining the actual source and test assertions in
your own words. This outline does not constitute a recording or submission.
