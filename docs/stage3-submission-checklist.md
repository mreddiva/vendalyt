# Stage 3 submission checklist

The implementation covers the four graded topics. Submission is complete only
after the student records and submits a 5–10 minute demo and provides accessible
application source. Local test success alone does not complete those deliverables.

## Rubric cross-check

| Requirement | Evidence to show | Status |
| --- | --- | --- |
| SQL injection discussion and related code — 7% | `backend/routes/items.py` ORM writes, `backend/routes/reports.py:report_conditions`, `backend/validation.py`, `backend/tests/test_stage3_security.py` | Implemented and tested; explain on video |
| Meaningful indexes, each query/feature and justification — 6% | `backend/models.py`, `backend/sql/stage3_indexes.sql`, query mapping below, Phase 2 actual plans | Implemented and tested; explain on video |
| Transactions, concurrency, isolation choice — 6% | Route commits, `backend/app.py` rollback handlers, `backend/tests/test_stage3_transactions.py`, READ COMMITTED rationale in STAGE3_NOTES | Implemented and tested; explain on video |
| AI usage discussion — 6% | Student-confirmed disclosure in STAGE3_NOTES section D | Documented; include in video |
| Final 5–10 minute demo | Separate 8–9 minute outline in `docs/demo-guide.md` | Student must record and submit |
| Application code link | Configured origin: https://github.com/mreddiva/vendalyt | Verify latest files are uploaded and TA has access; origin configuration alone does not establish either |
| Hosted app URL, if available | No cloud deployment performed in this work | Optional; localhost is not a remotely accessible hosted URL |
| Cloud extra credit | Both app/database hosted; TA can change data and see reports change | Not completed; optional 1% of course grade |

## Every index and the query or feature it supports

PostgreSQL automatically creates the primary-key/unique indexes below. They count
as indexes on the tables and should be distinguished from the three explicit
report indexes. SQL examples use parameter notation for explanation; actual
application requests are bound through SQLAlchemy/Psycopg.

| Index | Representative predicate/query | Specific application use and justification |
| --- | --- | --- |
| categories_pkey | `SELECT ... FROM categories WHERE id = :id` | Item validation via `db.session.get(Category, category_id)`; category relationship joins; unique category identity |
| categories_name_key | `SELECT ... FROM categories WHERE name = :name` | Seed/demo category-name lookups and unique-name enforcement; does not claim to accelerate the complete dropdown scan |
| platforms_pkey | `SELECT ... FROM platforms WHERE id = :id` | Sale validation/platform fee lookup and platform relationship joins |
| platforms_name_key | `SELECT ... FROM platforms WHERE name = :name` | Seed/demo platform-name lookups and unique-name enforcement |
| items_pkey | `SELECT ... FROM items WHERE id = :id` | Inventory find/edit/delete, sale validation, and sales-to-items joins |
| sales_pkey | `SELECT ... FROM sales WHERE id = :id` | Sale find/edit/delete and unique sale identity |
| sales_item_id_key | `SELECT ... FROM sales WHERE item_id = :item_id` | Item-to-sale lookup, derived sold status, duplicate-sale validation, unsold `NOT EXISTS`; enforces the concurrent one-sale-per-item invariant |
| idx_items_category_id | `SELECT ... FROM sales s JOIN items i ON i.id = s.item_id WHERE i.category_id = :category_id` | Analytics category filter; supplies eligible item IDs for matching sales using the existing sales.item_id unique index |
| idx_sales_sale_date | `SELECT ... FROM sales s JOIN items i ON i.id = s.item_id WHERE s.sale_date >= :start_date AND s.sale_date <= :end_date` | Analytics date-only filtering, report rows and financial totals; standalone leading date key works without platform equality |
| idx_sales_platform_date | `SELECT ... FROM sales s JOIN items i ON i.id = s.item_id WHERE s.platform_id = :platform_id AND s.sale_date >= :start_date AND s.sale_date <= :end_date` | Analytics platform filter with optional date range, report rows and totals; platform equality narrows the leading key before the date range |

The last three predicates are constructed in `report_conditions()` and applied
by both `sales_query()` and `financial_totals()` in `backend/routes/reports.py`.
The frontend Analytics report calls `/api/reports/profit`. Category, platform,
and dates can also be combined using AND. The composite index can support a
platform-only leading-prefix condition. Neither new sales index covers every
selected financial column, so these are not covering-index claims.

**Performance qualification:** these indexes provide suitable access paths for
selective queries as data grows. The actual small-dataset EXPLAIN comparisons did
not select the new indexes. Explain this honestly: an index is not a guarantee
of planner selection or faster execution, and maintenance/storage have a cost.
The rubric asks for meaningful queries and valid justification; it does not
explicitly require a measured benchmark speedup.

## Video and submission actions

1. Run `python3 run.py` and demonstrate a real data change reflected in a report.
2. Follow the Stage 3 outline in `docs/demo-guide.md`; show source code for
   injection protection, indexes/report predicates, commits/rollbacks and isolation.
3. Explain the confirmed Codex assistance in your own words. Do not imply that
   tests were personally run by you unless you have run them yourself.
4. Record 5–10 minutes and submit the recording as the course requires.
5. Ensure the repository contains the latest Stage 3 files, including newly
   created tests, SQL, and documentation. Check TA access to the submitted code
   link. No commit/push is performed by this checklist.
6. Supply a deployed URL only if you actually deploy. Cloud hosting is optional
   extra credit, and requires both the app and database plus a live mutation/report test.

Verification already recorded in Phase 4: 37 backend tests, two Chrome browser
workflows, frontend lint/build, and Python dependency checks passed. The active
`docs/phase-4-walkthrough.md` is historical Stage 2 documentation; current Stage 3
records have names beginning `stage3-` and are linked from STAGE3_NOTES and README.
