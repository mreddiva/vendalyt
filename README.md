# Vendalyt

A resale inventory and profitability app for Purdue CS348, built with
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