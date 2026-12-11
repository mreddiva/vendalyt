# Stage 3 Phase 4 — integration testing and documentation

## 1. Scope and outcome

This approved final phase verifies the existing application as an integrated
PostgreSQL application and consolidates Stage 3 evidence. It adds no production
feature or runtime dependency. The user confirmed the AI disclosure during this
phase. No deployment, recording, commit, or push was performed.

## 2. Files changed

| File | Purpose |
| --- | --- |
| frontend/tests/workflow.browser.cjs | Add item-edit persistence and duplicate-sale assertions |
| STAGE3_NOTES.md | Consolidated sections A–F, lecture mapping, rubric, limitations |
| README.md | Stage 3 links, existing-database index setup, accurate test count/fixtures and Git statement |
| docs/demo-guide.md | Separate 8–9 minute Stage 3 presentation outline; replace obsolete future-work answer |
| docs/stage3-phase4-integration.md | This separate phase record |

Earlier Phase 2 model/index changes and Phase 1–3 tests remain in place. Historical
Stage 2 walkthroughs are snapshots, not the latest Stage 3 verification record.

## 3. Source additions and line-by-line explanation

In `frontend/tests/workflow.browser.cjs`, immediately after creation returns the
new item ID, these statements exercise an actual browser edit:

```js
await page.getByRole('button', { name: `Edit ${name}`, exact: true }).click()
await page.getByLabel('Condition', { exact: true }).fill('Very good')
await page.getByRole('button', { name: 'Save changes', exact: true }).click()
await page.getByRole('status').filter({ hasText: 'Item updated.' }).waitFor()
assert.equal((await get('/items')).find((entry) => entry.id === itemId).condition, 'Very good')
```

1. Locate the exact edit button belonging to this test's uniquely named item.
2. Change the condition through its accessible form label.
3. Submit the same form used by an application user.
4. Wait for the successful update announcement before checking persistence.
5. Fetch fresh backend inventory, find the created ID, and assert its stored condition.

After the first sale's $34 profit assertion, the following block verifies that a
second sale for that same item is rejected:

```js
const duplicate = await page.request.post(`${base}/api/sales`, { data: {
  item_id: itemId, platform_id: platform.id, sale_price: '160.00',
  shipping_cost: '10.00', sale_date: '2026-11-02',
} })
assert.equal(duplicate.status(), 409)
assert.ok((await duplicate.json()).error)
assert.equal((await get('/sales')).filter((entry) => entry.item_id === itemId).length, 1)
```

1. POST to the real sales endpoint using Playwright's HTTP client.
2. Supply the existing test item/platform and valid sale price, so an invalid price
   or missing relationship cannot explain rejection.
3. Supply valid shipping/date fields for the same reason.
4. Close the JSON data and request objects; await the actual server response.
5. Require the documented conflict status, HTTP 409.
6. Require the JSON error contract without depending on internal SQL details.
7. Independently fetch sales and require exactly one sale for this item.

The final PASS message now names inventory editing and duplicate rejection as
well as the existing workflow checks. It prints only after all assertions pass.
This sequential duplicate check complements the Phase 3 test that forces two
requests to pass validation concurrently and observes a real unique violation.
No browser interception is used for this duplicate request.

## 4. Integration and data flow

The browser uses React forms → relative `/api` requests → Vite proxy → Flask
routes → SQLAlchemy/Psycopg → PostgreSQL. Reports and dropdowns return from backend
queries. Tests compare live lookup data with options and compare report values
with the created/edited sale. The inventory regression also performs independent
SQL checks. No frontend sample arrays replace database results.

## 5. Verification performed

From the repository root with PostgreSQL and both application servers running:

```sh
backend/.venv/bin/python -m unittest discover -s backend/tests -q
env NODE_PATH=/private/tmp/vendalyt-qa/node_modules node frontend/tests/inventory.browser.cjs
env NODE_PATH=/private/tmp/vendalyt-qa/node_modules node frontend/tests/workflow.browser.cjs
```

From `frontend/`:

```sh
npm run lint
npm run build -- --outDir /private/tmp/vendalyt-stage3-final-build
```

All **37 backend tests passed**. Both installed-Chrome browser scripts passed.
Lint passed and Vite 8.2.2 built successfully; the temporary output location
avoids replacing repository artifacts. Playwright was installed separately under
`/private/tmp/vendalyt-qa`; it was not added to application dependencies.

The workflow verified creation/editing, dynamic platforms, sale CRUD, $34 then
$70 profit, rejected duplicates, dashboard agreement, combined filters/reset,
reload persistence, sale deletion restoring unsold/report state, empty results,
mobile layout, and no page errors. The inventory script verified dynamic
categories, CRUD, independent SQL persistence, confirmation cancellation,
mobile overflow, and deliberate mocked-503 error/retry behavior.

Transaction test output confirmed independent visibility after commit, rollback
restoring 100, READ COMMITTED changing 100 to 120 after a writer commits, and
competing requests producing one committed sale plus one 23505/HTTP 409 rollback.

## 6. Data safety and cleanup

No database reset, table drop, automatic seeding, or existing-record rewrite was
used for integration. Browser scripts delete their own uniquely named records
in cleanup. Such committed create/delete cycles can advance sequence IDs.
Most backend tests roll back private fixtures; transaction tests remove only
their own newly generated private schema. Do not describe all tests as operating
inside one uncommitted transaction: independent-connection tests require commits.
No claim is made that sequence counters remain unchanged.

## 7. Course alignment

The source additions are verification of relational updates, uniqueness, and
transaction outcomes, rather than new course features. SQLInCode slides 20–27
support ORM use; RelationalModel slides 24 and 26–29 support keys and integrity;
TransactionsConcurrency slides 9–11 and 15 support commit/rollback and the
check-then-act race. Browser automation is a NECESSARY EXTENSION for verifying
integration through the actual interface. Exact PDF filenames, classifications,
index concepts, and isolation mappings appear in STAGE3_NOTES section E.

## 8. Documentation and AI disclosure

STAGE3_NOTES has the required injection, indexes, transactions/isolation, AI use,
course mapping, and tests/limitations sections, plus the weighted rubric table.
The student confirmed using only Codex, writing most backend queries/database
work, and originating the index/isolation decisions. Codex supported implementation
and integration. Automated runs are attributed to Codex; the documentation does
not invent personal testing or line-by-line review by the student.

README now distinguishes Stage 2 from Stage 3, links each Stage 3 phase, gives the
idempotent existing-database index command, states the current 37-test count,
explains both rollback and committed-schema fixtures, and corrects the obsolete
statement that no Git repository exists. The demo guide retains Stage 2 preparation
and adds a separate Stage 3 8–9 minute outline.

## 9. Limitations and risks

The small dataset's actual plans did not choose the three new indexes. Their
installation and suitability are verified; speedup is not. READ COMMITTED remains
the default, and report rows/totals can observe different concurrent commits.
Browser verification covers installed Chrome, not every browser. Its $34 example
requires a platform whose illustrative default fee is 10%. Concurrent-sale testing
covers the unique-sale invariant, not every possible business-rule race. Course
credit and the student's ability to explain the work are not automated guarantees.

## 10. How to run and demonstrate

From the project root, run `python3 run.py`, wait for “Vendalyt is ready”, and open
http://127.0.0.1:5173. Ctrl+C stops Flask and Vite; PostgreSQL and saved records
remain available. Existing setup needs no reseed. First-time dependency/database
setup and troubleshooting are in README. Use the separate Stage 3 outline in
`docs/demo-guide.md` to prepare a 5–10 minute recording; none was recorded here.

## 11. Completion status

The authorized four Stage 3 implementation phases are documented and locally
verified. The user's AI disclosure confirmation is incorporated. The student
still needs to rehearse, record, and submit the required presentation themselves.
No further deployment or publication action is implied.
