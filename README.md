# Vendalyt

A resale inventory and profitability app, built with
React/Vite, Flask/SQLAlchemy, and PostgreSQL.

- Add, edit, and delete inventory and sales.
- View profit, revenue, and inventory metrics.
- Filter reports by category, platform, and sale date.

## Run locally

With dependencies and the database configured, run from the project root:

```sh
python3 run.py
```

Open **http://127.0.0.1:5173** after “Vendalyt is ready” appears.
Press **Ctrl+C** to stop the app. Saved data remains in PostgreSQL.

For a fresh installation, see [setup and reference](docs/setup-and-reference.md#first-time-setup-on-another-mac).

## Cloud deployment

Live demonstration: **https://vendalyt.uc.r.appspot.com**. The public app is
writable without sign-in, so use synthetic data only. The React production
build and Flask REST API run together on Google App Engine Standard (Python
3.13); SQLAlchemy and psycopg access the Cloud SQL for PostgreSQL database via
the Cloud SQL Python connector. The password comes from Secret Manager. The
service uses an F1 instance, scales to zero, and has a maximum of one instance.

App Engine is a platform as a service (PaaS) on public cloud infrastructure:
Google manages the application runtime and provisions instances on demand.
Cloud SQL provides a managed database, and both services use pay-as-you-go
pricing subject to applicable free allowances and credits.

To deploy an updated version from the project root, with the existing Google
Cloud resources and permissions configured:

```sh
cd frontend
npm ci
npm run build
cd ..
gcloud config set project vendalyt
gcloud meta list-files-for-upload
gcloud app deploy app.yaml --project=vendalyt
```

The upload preview must include `frontend/dist/` and must not include `.env`,
database backups, or other private files. App Engine installs the root
`requirements.txt` and uses the Gunicorn factory entry point in `app.yaml`.
Cloud settings are `INSTANCE_CONNECTION_NAME`, `DB_USER`, `DB_NAME`,
`DB_PASSWORD_SECRET_VERSION`, and `CLOUD_SQL_CONNECTOR`. `DB_HOST` and
`DB_PORT` are optional local proxy overrides. The local setup uses
`DATABASE_URL` in `backend/.env` instead; never commit credentials.

The initial migration used a custom-format `pg_dump` backup and `pg_restore`
through Cloud SQL Auth Proxy on local port 5434. The target was inspected
first, and restore omitted local owners and privileges. Do not repeat a
restore over existing data: back up and inspect the target first. The local
backup in `.pgdata/` is Git-ignored and contains database records.

On December 11, 2026, public Chrome workflows verified inventory and sales
CRUD, duplicate-sale rejection, reports and filters, dashboard totals, and
refresh persistence. Test records were removed and Cloud SQL counts returned
to 7 items and 4 sales. Cloud SQL indexes and READ COMMITTED isolation were
verified; the local backend suite passed 37 tests, and cloud test schemas
exercised CRUD, reports, commits, rollback, and concurrent sale protection.
The Cloud SQL Python connector works with this instance's shared CA; Google
notes that Python connector connections with a shared CA do not verify server
identity. See [Cloud SQL language connectors](https://cloud.google.com/sql/docs/postgres/language-connectors).

### Extra-credit demonstration

1. Open the public URL and add a synthetic inventory item; edit it and refresh.
2. Record a sale and show the updated dashboard and profitability report.
3. Filter by category, platform, and date; edit the sale and show the update.
4. Delete the demonstration sale and item; show the report change.
5. Explain the cloud architecture, constraints, indexes, parameterized queries,
   transactions, and READ COMMITTED isolation.

### Costs and cleanup

In Google Cloud Console, use **Billing → Reports** to monitor charges and
**Billing → Credits** to check the educational credit's remaining amount and
expiration. The $20 alerts-only budget sends warnings; it does not stop spending.
Cloud SQL compute, its 10 GB SSD, backups, App Engine use, build artifacts,
Cloud Storage, and Secret Manager can incur charges.

Keep the application and database available through **December 23, 2026,
11:59 PM America/Indiana/Indianapolis**. After grading, review and preserve any
data you need, then use the console to disable the App Engine application and
remove unused versions. Review Cloud SQL backups and delete the Cloud SQL
instance when the data is no longer needed; stopping the app alone does not
stop database or storage charges. Review and remove unneeded Artifact Registry
images (currently `gae-standard` in `us-central1`), the
`staging.vendalyt.appspot.com` and `vendalyt.appspot.com` buckets, and Secret
Manager secrets and versions. Inspect each resource before removal. The build
account's staging-bucket Storage Admin and project-level Artifact Registry
Create-on-push Writer permissions should also be reviewed. Check Billing again
for remaining charges and avoid deleting shared
resources used by other projects. These cleanup actions can permanently delete
data and should be performed only after the grading period.

## Tests

With PostgreSQL running, from the project root:

```sh
backend/.venv/bin/python -m unittest discover -s backend/tests -v
cd frontend
npm run lint
npm run build
```

## Documentation

- [Stage 3 implementation notes](STAGE3_NOTES.md)
- [Submission checklist and index/query mapping](docs/stage3-submission-checklist.md)
- [Demo guide](docs/demo-guide.md)
- [Detailed setup, API, and testing reference](docs/setup-and-reference.md)

## AI Usage and Personal Contributions

I used **OpenAI Codex** as a development assistant throughout this project. I designed the database schema, developed the backend logic and queries, and determined the implementation approaches for all Stage 2 and Stage 3 requirements based on the concepts we learned in class. The project's database architecture, logic, and technical ideas were my own, while I used AI as a tool to help me as I developed.

### Stage 2 Contributions

For Stage 2, I designed the relational database schema such as: tables, primary keys, foreign keys, and relationships. I developed the backend queries and logic for CRUD operations such as: inserting, updating, and deleting inventory/sales records. I also developed the filtering and reporting queries using SQL joins, aggregate functions, and selection, along with the logic for calculating revenue, expenses, net profit, and profit margins. I also implemented database functionality for dynamically getting the categories and marketplaces in the dropdowns and ensured that reports reflected these changes made to the database.

### Stage 3 Contributions

For Stage 3, I determined the SQL injection protection approach using queries + parameters, ORM, and input validation. I chose database indexes based on my application's existing queries and report requirements, with concepts such as B+ trees, search keys, equality and range queries, and page I/O costs that we learned in class. I also designed the transaction logic such as: transaction boundaries, commit and rollback operations, and database integrity constraints. I evaluated potential concurrency issues, such as multiple users wanting to sell the same inventory item, and determined how to maintain database consistency. Finally, I selected the transaction isolation level that was best based on my application's needs and the consistency/concurrency tradeoffs from class.

### How I Used AI

I mainly used Codex to help organize the implementation into manageable phases and made sure that each component integrated smoothly. The development process began with database schema design, backend queries and CRUD operations, filtering and reporting functionality, frontend and backend integration, SQL injection protection, database indexing, transaction management, and finally integration testing and debugging.

Although I developed the underlying database logic and implementation approaches myself, I used Codex to learn how to translate the concepts taught in class into the specific syntax and functionality of SQLAlchemy and PostgreSQL. Since some course examples used traditional SQL or MySQL, AI helped me understand how to apply those same concepts within my chosen technology stack. I also used Codex to identify and correct mistakes I encountered during development, debug errors, resolve integration issues, and improve code readability and documentation.

### Review and Verification

I reviewed the implementation to ensure that the database queries, backend logic, indexes, transaction handling, and isolation-level choices aligned with the concepts taught in class. I used AI-assisted testing and debugging to help verify that the frontend, backend, and database integrated correctly and that the Stage 2 functionality remained intact after implementing Stage 3. Throughout the development process, I used AI as a learning and troubleshooting resource rather than as a replacement for my own understanding of the application.
