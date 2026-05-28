# Document Access Grant Service

A robust, high-performance async REST API built with **FastAPI**, **SQLAlchemy 2.0 (async)**, **Alembic**, and **PostgreSQL** that manages document access grants between users. Features granular permissions, custom expiration checks, transactional conflict resolution, and structured audit logs.

---

## Technical Stack
- **Python**: 3.11+
- **Framework**: FastAPI
- **Database**: PostgreSQL (Docker-based)
- **ORM & Driver**: SQLAlchemy 2.0 (Async) + `asyncpg`
- **Migrations**: Alembic
- **Validation**: Pydantic v2
- **Testing**: `pytest` + `pytest-asyncio` + `httpx`
- **Logging**: `structlog` (Structured JSON Logging)

---

## Seed Data (Deterministic UUIDs)

These entities are seeded automatically upon database migration:

### Users
- **Alice**: `a1a1a1a1-a1a1-a1a1-a1a1-a1a1a1a1a1a1`
- **Bob**: `b2b2b2b2-b2b2-b2b2-b2b2-b2b2b2b2b2b2`
- **Carol**: `c3c3c3c3-c3c3-c3c3-c3c3-c3c3c3c3c3c3`

### Documents
- **Q1 Report**: `d1d1d1d1-d1d1-d1d1-d1d1-d1d1d1d1d1d1`
- **Product Roadmap**: `d2d2d2d2-d2d2-d2d2-d2d2-d2d2d2d2d2d2`
- **Budget 2026**: `d3d3d3d3-d3d3-d3d3-d3d3-d3d3d3d3d3d3`

---

## Quick Start Guide

### 1. Spin up PostgreSQL via Docker
Run the following command at the root of the workspace to start the database container:
```bash
docker-compose up -d
```

### 2. Install Python Dependencies
Ensure you have Python 3.11+ installed. Set up a virtual environment and install dependencies:
```bash
python -m venv venv
# Windows
.\venv\Scripts\activate
# macOS/Linux
source venv/bin/activate

pip install poetry
poetry install
```
*(Alternatively, install packages directly using `pip install -e .` or `pip install fastapi uvicorn pydantic[email] sqlalchemy[asyncio] asyncpg alembic structlog pytz pytest pytest-asyncio httpx`)*

### 3. Run Database Migrations
Run Alembic migrations to create the custom schema `grants_svc`, set up the tables, and seed the static data:
```bash
alembic upgrade head
```

### 4. Start the REST API
Run the Uvicorn dev server:
```bash
uvicorn app.main:app --reload --port 8000
```
Visit http://127.0.0.1:8000/docs to explore the interactive Swagger documentation.

---

## API Endpoints

All write and revoke endpoints require the caller to authenticate their identity using the `X-User-ID` header.

### 1. `POST /grants` — Create a Grant
Creates an access grant for a document.
- **Header**: `X-User-ID: <User_UUID>` (The creator of the grant)
- **Body**:
  ```json
  {
    "document_id": "d1d1d1d1-d1d1-d1d1-d1d1-d1d1d1d1d1d1",
    "grantee_id": "b2b2b2b2-b2b2-b2b2-b2b2-b2b2b2b2b2b2",
    "permission": "view",
    "expires_at": "2026-12-31T23:59:59Z"
  }
  ```
- **Rules**:
  - `expires_at` must be at least 1 minute in the future.
  - Only one active grant is permitted per `(grantee_id, document_id)` pair.

### 2. `GET /grants` — List Grants
Retrieves a list of grants, with optional query filters.
- **Filters**:
  - `grantee_id` (UUID)
  - `document_id` (UUID)
  - `creator_id` (UUID)
  - `is_active` (boolean)

### 3. `GET /grants/{grant_id}` — Retrieve a Single Grant
Retrieves details of a specific grant by ID.

### 4. `DELETE /grants/{grant_id}` — Revoke a Grant
Soft-deactivates an active grant.
- **Header**: `X-User-ID: <User_UUID>` (The caller)
- **Rules**:
  - Only the creator of the grant is authorized to revoke it.
  - Cannot revoke already-revoked or expired grants.

### 5. `GET /grants/{grant_id}/check` — Check Grant Status
Returns status flags, active permission, and remaining seconds of validity.

### 6. `GET /grants/summary` — Grant Summary (Bonus)
Provides high-level aggregated statistics (total grants, active/inactive counts, counts grouped by permission).

---

## Running the Test Suite

The test suite contains both unit tests (covering validations and auth business rules) and integration tests (validating all routes and status codes against the real running Postgres container).

```bash
pytest
```
*Note: Make sure your Docker container is up when running tests, as the integration suite validates operations against the real DB.*
