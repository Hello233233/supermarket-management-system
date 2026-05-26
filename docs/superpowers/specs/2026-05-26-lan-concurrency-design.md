# LAN Concurrency Demo Design

## Goal

Enable a course-demo deployment where the Flask supermarket system runs on one Windows host with local SQL Server, and 2-5 devices on the same LAN can access and operate the app at the same time.

## Scope

- Add a Waitress-based LAN startup entry point.
- Keep the existing Flask development startup path unchanged.
- Document the LAN startup command and access URL format.
- Add lightweight verification for the LAN startup configuration and a small manual acceptance path for 2-5 concurrent users.

## Non-Goals

- No SQL schema changes.
- No business logic changes.
- No formal load testing or performance tuning.
- No restructuring of `app/`, `tests/`, `sql/`, or `docs/`.
- No changes to the old `作业提交/` directory.

## Runtime Design

The existing `run.py` remains the local development entry point. It continues to use Flask's built-in server and the existing `APP_HOST` / `APP_PORT` settings.

A new LAN entry point, `run_lan.py`, will be added at the repository root. It will:

- load `.env` using the same bootstrap pattern as `run.py`;
- create the Flask app through `create_app()`;
- serve the app with `waitress.serve()`;
- listen on `LAN_HOST`, defaulting to `0.0.0.0`;
- listen on `LAN_PORT`, defaulting to `APP_PORT` or `5000`;
- use `LAN_THREADS`, defaulting to `8`, which is enough for the 2-5 device course demo target.

This keeps LAN demo behavior explicit without changing the safer local-only default in `.env.example`.

## Configuration

`requirements.txt` and `pyproject.toml` will include `waitress`.

`.env.example` will add:

- `LAN_HOST=0.0.0.0`
- `LAN_PORT=5000`
- `LAN_THREADS=8`

The current SQL Server configuration remains unchanged. For this design, Flask and SQL Server run on the same computer, so the application continues to connect to the local SQL Server through the existing environment variables.

## Database Thread Boundary

The LAN demo uses Waitress threads, so the implementation must keep SQLAlchemy sessions request-scoped.

The existing database helper already follows this shape:

- the SQLAlchemy `Engine` and `sessionmaker` are application-level objects stored in `app.extensions`;
- `get_session()` creates a `Session` inside Flask's request context `g`;
- `close_session()` removes and closes that request's `Session` during teardown;
- services and repositories receive the request's `Session` instead of caching one globally.

The implementation must preserve that boundary. A SQLAlchemy `Session` or raw pyodbc connection must not be shared between Waitress worker threads. If any future background thread or out-of-request task is added, it must create and close its own `Session` from the session factory.

For the 2-5 device course demo target, the current SQLAlchemy engine pool behavior is sufficient as long as sessions are closed at request teardown. `LAN_THREADS=8` is intentionally modest and stays below the default SQLAlchemy QueuePool capacity for short web requests. This feature will not add new database pool tuning unless verification shows a concrete failure.

## Access Flow

1. The host computer starts SQL Server and the Flask app with the LAN entry point.
2. The host computer finds its LAN IPv4 address.
3. Other devices on the same LAN open `http://<host-lan-ip>:5000`.
4. Users log in with separate demo accounts and operate role-appropriate pages.

The target acceptance scenario is 2-5 simultaneous devices, not high-volume request pressure.

## Error Handling

If the app cannot start, the failure should surface in the terminal with the underlying Python, Waitress, Flask, or database error.

If another device cannot access the app, the documented checks are:

- confirm the host is running `run_lan.py`;
- confirm the URL uses the host LAN IPv4 address, not `127.0.0.1`;
- confirm the device is on the same LAN;
- confirm Windows firewall allows inbound traffic on the selected port.

These checks stay in documentation rather than adding runtime logic.

## Verification

Automated verification will stay narrow:

- a focused test should verify the LAN startup option defaults and environment overrides;
- a focused test should verify that separate Flask request contexts receive separate SQLAlchemy `Session` objects while sharing the same engine/session factory;
- full regression should still pass through the project virtual environment;
- lint should pass.

Manual acceptance will verify:

- host starts the LAN server;
- a second device can open the login page through the LAN URL;
- 2-5 browser sessions can log in with different roles;
- representative pages load for admin, cashier, warehouse, and finance roles.

## Files

Expected implementation files:

- Create: `run_lan.py`
- Modify: `requirements.txt`
- Modify: `pyproject.toml`
- Modify: `.env.example`
- Modify: `docs/operations.md`
- Test: `tests/unit/test_lan_startup.py`
- Test: `tests/unit/test_db_session_threading.py`

## Risks

The main risk is environmental rather than application-level: Windows firewall, incorrect LAN IP selection, or SQL Server not running. The implementation will avoid hiding those failures. Documentation will state the checks plainly.

The second risk is confusing development and demo startup modes. Keeping `run.py` and `run_lan.py` separate avoids changing current developer behavior.

The third risk is accidental database session sharing under Waitress threads. The design relies on request-scoped sessions through Flask `g`; the implementation plan must include a focused regression test for that behavior before adding the LAN startup entry point.
