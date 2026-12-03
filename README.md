# WooCommerce CRM

A web-based CRM for managing WooCommerce customers and orders, generating AI-assisted customer insights and email drafts, and reviewing communications before sending them.

## Table of contents

- [Features](#features)
- [Technology](#technology)
- [Project structure](#project-structure)
- [Architecture diagram](#architecture-diagram)
- [Requirements](#requirements)
- [Run locally with SQLite](#run-locally-with-sqlite)
  - [Backend](#backend)
  - [Frontend](#frontend)
- [Load fictional demo data](#load-fictional-demo-data)
- [Use PostgreSQL (optional)](#use-postgresql-optional)
- [Configuration](#configuration)
- [Authentication and request flow](#authentication-and-request-flow)
- [Integrations and behavior](#integrations-and-behavior)
- [API overview](#api-overview)
- [Tests and checks](#tests-and-checks)
- [Current MVP boundaries](#current-mvp-boundaries)

## Features

- **Dashboard:** customer/order totals, revenue, recent orders, and recent activity.
- **Customers:** create, edit, search, delete, and view a customer's order history.
- **Orders:** list and filter orders by status and date.
- **WooCommerce:** manually synchronize customers and orders from the WooCommerce REST API.
- **AI insights:** ask questions about CRM records, generate customer summaries and recommendations, and draft personalized emails.
- **Email management:** create templates, save communication drafts, approve emails, and send approved messages through SMTP.
- **Authentication:** admin login with signed JWT bearer tokens; logout revokes the active token server-side.
- **Settings:** see whether WooCommerce, Groq, and SMTP integrations are configured without exposing credentials.

## Technology

| Area | Technologies |
| --- | --- |
| Frontend | Next.js App Router, React, JavaScript/JSX, Tailwind CSS, Axios |
| Backend | Python, FastAPI, Pydantic |
| Database | PostgreSQL or SQLite, SQLAlchemy async sessions, Alembic migrations |
| WooCommerce | WooCommerce REST API, asynchronous `httpx` client |
| AI | LangChain, Groq, asynchronous calls, structured Pydantic output |
| Email | SMTP |
| Tests | Pytest, Jest |

## Project structure

```text
backend/
  app/
    api/                 FastAPI routes and authentication dependencies
    core/                Environment-backed settings
    database/            Async SQLAlchemy engine and session
    models/               Users, revoked tokens, customers, orders, email records
    schemas/              Request and response validation
    services/             WooCommerce, AI, and SMTP integrations
    main.py               App startup, migrations, admin bootstrap
    seed_demo.py          Idempotent fictional data seeder
  alembic/                Database migrations
  tests/                  API, integration, edge-case, AI, and startup tests
  requirements.txt
  .env.example
frontend/
  app/                    Dashboard and feature pages (JSX)
  components/             Shared application shell and UI
  services/               Shared Axios API helper
  tests/                  Jest tests
  .env.example
docker-compose.yml        Optional local PostgreSQL service
```

## Architecture diagram

```mermaid
flowchart LR
    Admin[Admin user] --> UI[Next.js frontend<br/>JSX, Tailwind CSS, Axios]
    UI -->|REST requests with JWT| API[FastAPI backend]
    API -->|Async SQLAlchemy| DB[(PostgreSQL or SQLite)]
    API -->|Async HTTP via httpx| WC[WooCommerce REST API]
    API -->|LangChain async| Groq[Groq API]
    API -->|Approved email delivery| SMTP[SMTP server]
    Startup[Backend startup] -->|Alembic migrations| DB
```

## Requirements

- Python 3.10 or later
- Node.js 18.18 or later and npm
- Docker Desktop only if you want to run the optional PostgreSQL service

SQLite is used by default if `DATABASE_URL` is not set. The backend resolves relative SQLite paths from the `backend/` directory, independent of the shell's current folder.

## Run locally with SQLite

Open two PowerShell terminals at the repository root.

### Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:DATABASE_URL = "sqlite:///./crm.db"
fastapi dev app/main.py
```

The API is available at `http://localhost:8000`; interactive API documentation is at `http://localhost:8000/docs`. On startup, the backend applies pending Alembic migrations and creates the initial admin account if the `users` table is empty.

### Frontend

In the second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:3000`. If this is a fresh database and no admin credentials have been configured, the development login is:

```text
Email:    admin@example.com
Password: change-this-before-deploying
```

Change the development password and `SECRET_KEY` before exposing the app or using it outside local development.

## Load fictional demo data

Use a separate SQLite file for demo records. Run these commands from `backend/` before starting the API:

```powershell
$env:DATABASE_URL = "sqlite:///./crm_demo.db"
python -m alembic upgrade head
python -m app.seed_demo
fastapi dev app/main.py
```

The seeder is idempotent and creates or refreshes 5 fictional customers, 6 orders, 1 email template, and 2 communications. Demo customer addresses use `example.com`; do not use them for real email delivery. For a fresh demo database, the default development login above applies unless `ADMIN_EMAIL` or `ADMIN_PASSWORD` is configured.

## Use PostgreSQL 

From the repository root, start the Compose database:

```powershell
docker compose up -d db
```

Copy `backend/.env.example` to `backend/.env`. Update its `DATABASE_URL` to match the local Compose service:

```text
DATABASE_URL=postgresql+psycopg://crm:local-dev-password@localhost:5432/crm
```

The Compose service uses database `crm`, user `crm`, password `local-dev-password`, and port `5432`. Start the API from `backend/` using the commands above. The backend uses SQLAlchemy's async sessions for requests; Alembic's synchronous migrations are run in a worker thread during startup.

## Configuration

Put backend configuration in `backend/.env` and frontend configuration in `frontend/.env.local`. Never put WooCommerce, Groq, database, or SMTP secrets in `NEXT_PUBLIC_*` variables.

| Variable | Description |
| --- | --- |
| `DATABASE_URL` | Database URL. Defaults to SQLite at `backend/crm.db` when unset. |
| `SECRET_KEY` | Secret used to sign JWT access tokens. Set a long, random value. |
| `ADMIN_EMAIL`, `ADMIN_PASSWORD` | Credentials for the initial admin account. The account is created only when the user table is empty. |
| `FRONTEND_ORIGIN` | Frontend origin allowed by backend CORS; defaults to `http://localhost:3000`. |
| `WOOCOMMERCE_URL` | Base URL of the WooCommerce store. |
| `WOOCOMMERCE_CONSUMER_KEY`, `WOOCOMMERCE_CONSUMER_SECRET` | WooCommerce REST API credentials. |
| `GROQ_API_KEY`, `GROQ_MODEL` | Groq credentials and model for AI features. |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM`, `SMTP_USE_TLS` | SMTP connection and sender settings. |
| `NEXT_PUBLIC_API_URL` | Frontend API base URL; defaults to `http://localhost:8000/api`. |

Use least-privilege WooCommerce credentials and keep `.env` files out of version control.

## Authentication and request flow

- `POST /api/auth/login` returns a 12-hour JWT.
- Include it on protected API requests as `Authorization: Bearer <token>`.
- `POST /api/auth/logout` stores the token ID in the database until its expiry. Requests using a revoked token receive `401`; log in again to get a new token.
- The frontend stores the active token in browser local storage and calls the logout endpoint before clearing it. If the API is unavailable during logout, the frontend still clears the local token and shows the server error on the login screen.
- This MVP uses a single admin account and does not provide roles or multi-user administration.

## Integrations and behavior

- **WooCommerce:** customer and order synchronization is manual. Requests are asynchronous and paginated, with a maximum of 20 pages and 100 records per page for each resource.
- **AI:** LangChain calls Groq asynchronously and validates structured results. Ask responses contain `answer`; insights contain `summary` and `recommendations`; email drafts contain `subject` and `body`. AI features require `GROQ_API_KEY`.
- **Email:** messages must be approved before SMTP sending. If SMTP is not configured, sending returns an error; delivery is not simulated. Review AI-generated content before approval.
- **Data:** WooCommerce sync stores local customer/order records used by the dashboard and AI context. The app also supports manually created customers and locally stored templates and communications.
- **Currency:** order rows display each order's currency. The dashboard's revenue total is formatted as USD.

## API overview

All `/api` endpoints require a bearer token except `POST /api/auth/login`. `GET /health` is a public liveness check.

| Method and path | Description |
| --- | --- |
| `POST /api/auth/login` | Authenticate and issue a token |
| `POST /api/auth/logout` | Revoke the active token |
| `GET /api/auth/me` | Return the authenticated admin |
| `GET /api/dashboard` | Dashboard totals and recent activity |
| `GET /api/customers?q=...` | Search and list customers |
| `POST /api/customers` | Create a customer |
| `PUT /api/customers/{customer_id}` | Update a customer |
| `DELETE /api/customers/{customer_id}` | Delete a customer |
| `GET /api/customers/{customer_id}/orders` | Get a customer's order history |
| `GET /api/orders` | List orders; supports `status`, `start_date`, and `end_date` filters |
| `POST /api/sync/customers` | Synchronize WooCommerce customers |
| `POST /api/sync/orders` | Synchronize WooCommerce orders |
| `GET`, `POST /api/email-templates` | List or create email templates |
| `GET`, `POST /api/communications` | List communications or save a draft |
| `POST /api/communications/{communication_id}/approve` | Approve a draft |
| `POST /api/communications/{communication_id}/send` | Send an approved email through SMTP |
| `POST /api/ai/ask` | Ask a question about CRM data |
| `POST /api/ai/insights` | Generate customer insights; optional `customer_id` query parameter |
| `POST /api/ai/email-draft` | Generate a structured email draft |
| `GET /api/settings` | Return integration configuration status |
| `GET /health` | Check API liveness |

## Tests and checks

Run backend tests from `backend/`:

```powershell
.\.venv\Scripts\Activate.ps1
python -m pytest
```

Run frontend checks from `frontend/`:

```powershell
npm run lint
npm test -- --runInBand
npm run build
```

Backend tests cover authentication and token revocation, API behavior and edge cases, async database operations, demo seeding, WooCommerce pagination/errors, AI structured output, and startup migrations. Frontend Jest tests cover the Axios API helper and logout flow. External WooCommerce, Groq, and SMTP services are mocked in tests; real integration use requires valid credentials.

## Current MVP boundaries

- Synchronization is user-triggered; there is no scheduled/background sync.
- Authentication is for one admin account; there are no roles, invitations, or password-reset flows.
- AI and SMTP depend on separately configured third-party services.
- SQLite is suitable for local development; PostgreSQL is available for shared or deployed environments.
