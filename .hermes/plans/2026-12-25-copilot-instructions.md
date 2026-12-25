# Plan: Add .github/copilot-instructions.md

**Goal:** Create repository-specific Copilot instructions that summarize the build/test workflow, architecture, and coding conventions from the current codebase and existing instruction files.

## Current state

- `.github/copilot-instructions.md` does not exist.
- `AGENTS.md` is the primary repository instruction file and contains required domain, persistence, testing, and role rules.
- `README.md` is present but empty.
- `pyproject.toml` defines Python 3.13, FastAPI, SQLAlchemy, Pydantic, Alembic, pytest, and Ruff.
- The implementation is currently in an early phase: `app/main.py` has a health endpoint, SQLAlchemy has only `StaffInfo` and `ContractTypeLog`, and `app/schemas.py` is still a placeholder.
- `app/app.past/` is legacy reference material and must not be read or used as implementation code.
- `uv.lock` provides the reproducible dependency set.
- Tests currently cover settings and SQLAlchemy model definitions.
- No lint or test scripts are configured in `pyproject.toml`; commands should be run directly through `uv` and pytest.

## Proposed instructions

Create `.github/copilot-instructions.md` with concise sections covering:

1. **Build and run**
   - Activate the repository virtual environment before Python, uv, pytest, Ruff, or Alembic commands.
   - Use `uv add` / `uv add --dev` for dependency changes; do not add dependencies with `uv pip install`.
   - Run the app with `uv run uvicorn app.main:app --reload` (documented in `app/main.py` as `uv run uvicorn app.main:app`).
   - Run the full test suite with `source .venv/bin/activate && pytest`.
   - Run one test file with `pytest tests/test_config.py -q` or `pytest tests/test_models_def.py -q`.
   - Run a single test with `pytest tests/test_config.py::test_uri_matches_required_format -q`.
   - Run Ruff with `ruff check .` and `ruff format --check .` if formatting/lint validation is needed.
   - Run Alembic with `alembic upgrade head`; migrations live in `alembic/versions/`.
   - Note the project-specific virtualenv caveat: after activation verify `which python` points to the repository `.venv/bin/python`; fall back to `.venv/bin/python -m pytest` or create a Python 3.13 venv if the environment points outside the repository.

2. **Architecture**
   - `app/main.py`: FastAPI application entry point and health route; web UI is not implemented yet.
   - `app/config.py`: Pydantic Settings values and MySQL SQLAlchemy URI.
   - `app/database.py`: SQLAlchemy engine, session factory, and declarative `Base`.
   - `app/models.py`: only `StaffInfo` and `ContractTypeLog` are persistent models.
   - `app/schemas.py`: reserved for future Pydantic request/response schemas; currently intentionally empty.
   - `alembic/`: migration environment and the initial two-table migration.
   - `tests/`: pytest coverage for configuration and model definitions.
   - `requirements.md`, `holidays_acquisition_table.md`, and `AGENTS.md`: domain and implementation source of truth.

3. **Repository conventions**
   - Use `domain`-style pure functions for paid-holiday logic once implemented; do not put calculation logic in FastAPI routes or depend on `date.today()` directly.
   - Inject the reference date (`today`) into calculation functions for fixed-date tests.
   - Persist only `staff_info` and `contract_type_log`; do not create or reference `paid_holidays_log` or legacy databases in this phase.
   - Convert `contract_type` values such as `"8h"` into numeric working hours in domain logic rather than persisting integers in the schema.
   - Keep legacy `app/app.past/` out of imports and implementation work.
   - Treat `holidays_acquisition_table.md` as the acquisition-table SSOT; do not read or OCR `../年休付与一覧.png` in implementation or tests.
   - Separate acquisition-type classification (A-E/F) from lookup of holiday days by years of service.
   - Keep period and contract-type inputs in calculation APIs so future period/contract changes can be added without changing persistence scope.
   - Use Pydantic Settings and `_env_file=None` where tests need environment-only configuration.

## Steps

1. Create `.github/copilot-instructions.md` with the sections above.
2. Preserve exact repository-specific commands and constraints; do not add generic development advice or an exhaustive directory listing.
3. Keep the content concise enough for future sessions while incorporating `AGENTS.md`, `requirements.md`, `pyproject.toml`, and the observed test/app structure.
4. Validate that the file exists and inspect its headings/content.
5. Run no full test suite for a documentation-only change unless the repository has documentation validation configured.

## Acceptance criteria

- `.github/copilot-instructions.md` exists.
- It includes build/run, full-suite, single-file, and single-test commands where applicable.
- It describes FastAPI, Pydantic Settings, SQLAlchemy/Alembic, and the two persistent tables at an architectural level.
- It captures repository-specific domain restrictions without reproducing the entire `AGENTS.md`.
- It does not reference or modify `app/app.past/` or the legacy image in any implementation step.

## Risk

- A generic Copilot instructions file could duplicate `AGENTS.md`; avoid that by linking only the important repository-specific commands and current implementation layout.
