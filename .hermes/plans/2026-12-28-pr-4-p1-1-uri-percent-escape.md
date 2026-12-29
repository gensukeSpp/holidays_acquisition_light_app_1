# PR #4 P1-1 Implementation Plan

> **For Hermes:** This is an approval-only plan. corder may execute it only after the user approves.

**Goal:** Fix P1-1 in PR #4 so database passwords containing URL-reserved or percent characters are parsed and passed to both SQLAlchemy and Alembic without changing the host, database, or password.

**Reference:** `.github/reports/pr-4-review.md` section P1-1 and improvement recommendation 1.

**Selected Fix:**
- Build the SQLAlchemy URI with `sqlalchemy.engine.URL.create(...)`.
- Render the resulting URL with `render_as_string(hide_password=False)`.
- Before passing the rendered URL to `alembic Config.set_main_option(...)`, replace every literal `%` with `%%` so ConfigParser interpolation does not raise `ValueError` or alter the URL.
- Do not bypass Alembic interpolation by adding an unrelated database URL override.

**Scope:**
- Modify `app/config.py`.
- Modify `alembic/env.py`.
- Add focused regression coverage in `tests/test_config.py` or a closely related Alembic test module.
- Do not change P2/P3 findings, migration schema, or code under `app/app.past/`.

**Architecture:**
- `Settings.sqlalchemy_database_uri` remains a string property for existing callers.
- URL components remain typed separately: driver, user, password, host, port, database, and `charset=utf8` query parameter.
- Alembic receives the ConfigParser-safe URL representation and retrieves the original rendered URL through normal `%%` interpolation handling.

**Test Plan:**
- Verify passwords containing `@`, `#`, `%`, `?`, and `:` round-trip through `URL.create`, string rendering, and `make_url`.
- Verify the parsed username, password, host, port, and database exactly match the configured values.
- Verify ConfigParser/Alembic receives `%` safely. The test must cover at least a password containing `%1` and a URL containing the percent escape produced for it.
- Verify `alembic upgrade head --sql` exits successfully with the special-character password set in the environment and contains the existing migration DDL.
- Run targeted tests, then the full pytest suite and Ruff checks.

**Acceptance Criteria:**
- No password with `@`, `#`, `%`, `?`, or `:` changes the interpreted host or database.
- Alembic commands do not fail with ConfigParser interpolation errors.
- Existing URI behavior remains `mysql+pymysql`, port `3306` default, database `holidays_acquisition` default, and `charset=utf8`.
- P1-1 is covered by automated regression tests.
- No legacy or unrelated files are modified.

**Risks:**
- SQLAlchemy URL rendering is encoded for transport, while `make_url(...).password` should expose the original password; tests must compare parsed values rather than raw URI text.
- ConfigParser requires literal `%` escaping; a test that only checks raw URI rendering would miss the Alembic failure.
