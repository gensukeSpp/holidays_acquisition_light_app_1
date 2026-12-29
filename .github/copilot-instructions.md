# Copilot Instructions

## Project state

This repository is a Python 3.13 FastAPI/SQLAlchemy project for calculating paid-holiday acquisitions. The implementation is still in an early phase: `app/main.py` exposes only `/health`, while `app/models.py` defines the initial staff and contract schema.

- Read `requirements.md` for product behavior and `holidays_acquisition_table.md` for the acquisition master table.
- Treat `AGENTS.md` as repository policy in addition to these instructions.
- The htmx UI described in `requirements.md` is not implemented yet.
- `app/app.past/` is legacy reference material only. Do not import or port it into the implementation or tests.

## Build, test, and lint

Run commands from the repository root:

```bash
source .venv/bin/activate
python --version
```

The repository uses Python 3.13 and `uv` for dependency and environment management.

Dependency changes:

```bash
uv add <package>
uv add --dev <package>
```

Application:

```bash
uv run uvicorn app.main:app --reload
```

Tests:

```bash
python -m pytest
python -m pytest tests/test_config.py -q
python -m pytest tests/test_models_def.py -q
python -m pytest tests/test_config.py::test_uri_matches_required_format -q
```

If a bare `pytest` invocation cannot import `app`, use `python -m pytest` or `.venv/bin/python -m pytest`.

MySQL integration tests are opt-in and skip by default:

```bash
RUN_MYSQL_INTEGRATION=1 TEST_DB_NAME=<test-db> DB_PASSWORD=<password> \
  python -m pytest tests/test_migrations.py -q
```

The integration suite expects `DB_USER`, `DB_HOST`, and `DB_PORT` to be set when not using their defaults (`root`, `127.0.0.1`, `3306`).

`TEST_DB_NAME` must differ from `DB_NAME` (including the value resolved from `.env`). The suite fails fast when they match because the round-trip test runs `alembic downgrade base`, which drops tables in the target database.

Lint and format checks:

```bash
ruff check .
ruff format --check .
```

Database setup and migrations:

```bash
cp .env.example .env
# Set DB_PASSWORD and any environment-specific values.
alembic upgrade head
alembic revision --autogenerate -m "<description>"
```

Migration files belong in `alembic/versions/`. Alembic obtains the database URL from `app.config.settings`, not the placeholder in `alembic.ini`.

## Architecture

- `app/main.py` constructs the FastAPI application and is the current web entry point.
- `app/config.py` loads Pydantic Settings from `.env` or environment variables. Database passwords are required and SQLAlchemy URIs are built through `SQLAlchemy.URL` to preserve reserved characters.
- `app/database.py` owns the SQLAlchemy engine, `SessionLocal`, and declarative `Base`.
- `app/models.py` owns the only two persistence models:
  - `StaffInfo`: business-provided `staff_id` primary key plus `start_day`
  - `ContractTypeLog`: contract history with `staff_id`, string `contract_type`, and `changed_day`
- `app/schemas.py` is reserved for Pydantic request/response schemas and remains empty until the web phase.
- `alembic/env.py` imports models for autogeneration and replaces the placeholder database URL with `settings.sqlalchemy_database_uri`.
- `tests/` currently covers settings/URI behavior and SQLAlchemy DDL definitions.
- `requirements.md`, `holidays_acquisition_table.md`, and `AGENTS.md` are source documents for domain behavior.

Future implementation should follow separate layers: pure `domain/` calculation code, SQLAlchemy `models`/repository code, and FastAPI/htmx web code.

## Domain and database conventions

- Keep paid-holiday calculation logic outside FastAPI and database code.
- Inject the reference date into domain functions as `today`; do not call `date.today()` inside calculation logic.
- Keep future period and contract-history inputs in calculation APIs. Rollover and contract changes are out of scope for persistence in this phase.
- Store contract types as strings such as `"8h"` in `contract_type_log`; convert to numeric hours only in calculation code.
- Do not add `paid_holidays_log`, usage/balance models, or legacy database models.
- The initial `ContractTypeLog.changed_day` is `StaffInfo.start_day`.
- Award dates are fixed to April 1 and October 1.
- Employment-month mapping: October through March maps to April awards; April through September maps to October awards.
- Define and test one first-week rule; do not mix the legacy Sunday-based week-number and weekday cutoff implementations.
- Keep category classification (A-E/F) separate from acquisition-day lookup by years of service.
- Derive the acquisition category and day table from `holidays_acquisition_table.md`; do not read or OCR `../年休付与一覧.png`.
- For under-six-month conversion, make rounding and the zero-month case explicit in tests.
- Do not implement rollover, used-holiday, or remaining-balance calculations.

## Domain test coverage

New paid-holiday logic should include focused pytest coverage for:

- Every A-E master-table cell across 0.6 through 6.6 years of service.
- Category boundaries: 47/48, 72/73, 120/121, 168/169, and 216/217.
- March/September award-month transitions and first/second-week boundaries.
- First-week and Sunday-weekedge behavior.
- Under-six-month annualized workday conversion, rounding boundaries, 1-5 month cases, and month-zero handling.
- 1/2/3/4-month initial-award boundaries.
- Fixed-date valid-period lists for April and October award cohorts.
- Separation of category classification from years-of-service day lookup.
