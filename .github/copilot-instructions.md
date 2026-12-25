# Copilot Instructions

## Build and test

- Use Python 3.13 and activate the repository virtual environment before running project commands:

  ```bash
  cd /home/nabu_dvl/workspace/acquisition_holidays/normal
  source .venv/bin/activate
  ```

- Add dependencies with `uv add <package>` or `uv add --dev <package>`; the repository tracks dependencies in `pyproject.toml` and `uv.lock`.
- Run the FastAPI app with `uv run uvicorn app.main:app --reload`.
- Run the full pytest suite with `pytest`.
- Run one test file with `pytest tests/test_config.py -q` or `pytest tests/test_models_def.py -q`.
- Run one test function with `pytest tests/test_config.py::test_uri_matches_required_format -q`.
- Run Ruff with `ruff check .` and `ruff format --check .`.
- Apply migrations with `alembic upgrade head`; migration files belong in `alembic/versions/`.
- If activation leaves `python` outside `.venv/bin/python`, run `.venv/bin/python -m pytest` or recreate the environment with `uv venv --python 3.13`.

## Architecture

- `app/main.py` creates the FastAPI application. It currently exposes a health endpoint; the htmx UI is a future phase.
- `app/config.py` defines Pydantic Settings and builds the MySQL SQLAlchemy URI from `.env` or environment variables.
- `app/database.py` defines the SQLAlchemy engine, `SessionLocal`, and declarative `Base`.
- `app/models.py` contains the only two persistent models: `StaffInfo` and `ContractTypeLog`.
- `app/schemas.py` is reserved for Pydantic request/response schemas and is intentionally empty until the web phase.
- `alembic/` contains the migration environment and the initial staff and contract migration.
- `tests/` currently tests settings and SQLAlchemy model definitions.
- `requirements.md` defines the product behavior and UI scope. `holidays_acquisition_table.md` is the acquisition-table source of truth.

## Repository-specific conventions

- Keep paid-holiday calculation logic separate from FastAPI and database code.
- Accept the calculation reference date as a `today` parameter rather than calling `date.today()` inside domain logic.
- The only persistence tables are `staff_info` and `contract_type_log`. Do not add `paid_holidays_log` or legacy DB models in this phase.
- Store `contract_type` as strings such as `8h` in `contract_type_log`; convert it to numeric working hours in calculation code.
- Keep future period and contract-history inputs in calculation APIs so rollover and contract changes can be added later without changing persistence scope.
- Do not import, copy, refactor, or test `app/app.past/`; it is legacy reference material only.
- Do not use `../年休付与一覧.png` in implementation or tests. Use `holidays_acquisition_table.md` and verify that constants match every master-table cell.
- Keep acquisition category classification (A-E/F) separate from acquisition-day lookup by years of service.
- Preserve the 4/1 and 10/1 award dates and the repository's first-week boundary rules in domain tests.
