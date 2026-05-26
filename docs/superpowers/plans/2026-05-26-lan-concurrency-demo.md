# LAN Concurrency Demo Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a Waitress-based LAN demo startup path so 2-5 devices on the same local network can use the Flask supermarket system concurrently from one Windows host running local SQL Server.

**Architecture:** Keep `run.py` as the existing local development entry point and add a separate `run_lan.py` for LAN demos. The app keeps using SQLAlchemy `Engine` and `sessionmaker` as application-level shared objects, with request-scoped `Session` instances stored in Flask `g` and closed during teardown.

**Tech Stack:** Python 3.11+, Flask, SQLAlchemy, pyodbc, Waitress, pytest, ruff.

---

## File Structure

- Create `run_lan.py`: LAN-only Waitress entry point with environment loading, setting resolution, and `waitress.serve()`.
- Create `tests/unit/test_lan_startup.py`: focused tests for LAN host, port, and thread defaults plus environment overrides.
- Create `tests/unit/test_db_session_threading.py`: focused tests proving request-scoped `Session` behavior under the existing Flask context model.
- Modify `requirements.txt`: add the runtime Waitress dependency.
- Modify `pyproject.toml`: add the runtime Waitress dependency to package metadata.
- Modify `.env.example`: document `LAN_HOST`, `LAN_PORT`, and `LAN_THREADS`.
- Modify `docs/operations.md`: document development startup, LAN demo startup, LAN URL shape, and the request-scoped database session boundary.

---

### Task 1: Add Failing LAN Startup And DB Session Boundary Tests

**Files:**
- Create: `tests/unit/test_lan_startup.py`
- Create: `tests/unit/test_db_session_threading.py`

- [ ] **Step 1: Write failing LAN startup tests**

Create `tests/unit/test_lan_startup.py` with this content:

```python
from __future__ import annotations

import pytest

from run_lan import resolve_lan_settings


def test_resolve_lan_settings_defaults_to_lan_host_app_port_and_eight_threads(
    app, monkeypatch
) -> None:
    monkeypatch.delenv("LAN_HOST", raising=False)
    monkeypatch.delenv("LAN_PORT", raising=False)
    monkeypatch.delenv("LAN_THREADS", raising=False)
    app.config["APP_PORT"] = 5050

    settings = resolve_lan_settings(app)

    assert settings == ("0.0.0.0", 5050, 8)


def test_resolve_lan_settings_uses_environment_overrides(app, monkeypatch) -> None:
    monkeypatch.setenv("LAN_HOST", "192.168.1.10")
    monkeypatch.setenv("LAN_PORT", "5055")
    monkeypatch.setenv("LAN_THREADS", "4")

    settings = resolve_lan_settings(app)

    assert settings == ("192.168.1.10", 5055, 4)


@pytest.mark.parametrize(
    ("env_name", "env_value", "message"),
    [
        ("LAN_PORT", "abc", "LAN_PORT must be a positive integer."),
        ("LAN_PORT", "0", "LAN_PORT must be a positive integer."),
        ("LAN_THREADS", "-1", "LAN_THREADS must be a positive integer."),
    ],
)
def test_resolve_lan_settings_rejects_invalid_numbers(
    app, monkeypatch, env_name: str, env_value: str, message: str
) -> None:
    monkeypatch.setenv(env_name, env_value)

    with pytest.raises(ValueError, match=message):
        resolve_lan_settings(app)
```

- [ ] **Step 2: Write failing database session boundary tests**

Create `tests/unit/test_db_session_threading.py` with this content:

```python
from __future__ import annotations

from app.utils.db import get_session


def test_get_session_reuses_session_inside_one_request_context(app) -> None:
    with app.test_request_context("/same-request"):
        first = get_session()
        second = get_session()

        assert second is first


def test_get_session_creates_distinct_sessions_for_distinct_request_contexts(app) -> None:
    with app.test_request_context("/first-request"):
        first = get_session()
        session_factory = app.extensions["db_session_factory"]
        engine = app.extensions["db_engine"]

    with app.test_request_context("/second-request"):
        second = get_session()

        assert second is not first
        assert app.extensions["db_session_factory"] is session_factory
        assert app.extensions["db_engine"] is engine
```

- [ ] **Step 3: Run tests to verify they fail for the intended reason**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tests\unit\test_lan_startup.py tests\unit\test_db_session_threading.py -q
```

Expected: `tests/unit/test_lan_startup.py` fails during collection with `ModuleNotFoundError: No module named 'run_lan'`. The DB session test may not run yet because collection stops on the missing module.

- [ ] **Step 4: Commit failing tests**

Run:

```powershell
git add tests/unit/test_lan_startup.py tests/unit/test_db_session_threading.py
git commit -m "test: cover LAN startup settings and session scope"
```

Expected: commit succeeds with only the two new test files staged.

---

### Task 2: Add Waitress Dependency And LAN Startup Entry Point

**Files:**
- Create: `run_lan.py`
- Modify: `requirements.txt`
- Modify: `pyproject.toml`
- Test: `tests/unit/test_lan_startup.py`
- Test: `tests/unit/test_db_session_threading.py`

- [ ] **Step 1: Add Waitress to requirements**

Modify `requirements.txt` so the runtime dependencies include Waitress:

```text
Flask>=3.0,<4.0
Jinja2>=3.1,<4.0
Flask-WTF>=1.2,<2.0
WTForms>=3.1,<4.0
SQLAlchemy>=2.0,<3.0
pyodbc>=5.1,<6.0
python-dotenv>=1.0,<2.0
qrcode[pil]>=7.4,<8.0
openpyxl>=3.1,<4.0
waitress>=3.0,<4.0
pytest>=8.0,<9.0
ruff>=0.4,<0.5
```

- [ ] **Step 2: Add Waitress to package metadata**

Modify the `[project]` `dependencies` list in `pyproject.toml` so it contains:

```toml
dependencies = [
    "Flask>=3.0,<4.0",
    "Jinja2>=3.1,<4.0",
    "Flask-WTF>=1.2,<2.0",
    "WTForms>=3.1,<4.0",
    "SQLAlchemy>=2.0,<3.0",
    "pyodbc>=5.1,<6.0",
    "python-dotenv>=1.0,<2.0",
    "qrcode[pil]>=7.4,<8.0",
    "openpyxl>=3.1,<4.0",
    "waitress>=3.0,<4.0",
]
```

- [ ] **Step 3: Install the new dependency into the local virtual environment**

Run:

```powershell
.\.venv\Scripts\python.exe -m pip install -e .[dev]
```

Expected: command completes successfully and `waitress` is importable in `.venv`.

- [ ] **Step 4: Create the LAN startup entry point**

Create `run_lan.py` with this content:

```python
"""LAN bootstrap entry point for the Flask application."""

from __future__ import annotations

import os
from pathlib import Path

from waitress import serve

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover - available after dependency installation
    load_dotenv = None

from app import create_app


def bootstrap_environment() -> None:
    """Load local environment variables when python-dotenv is available."""
    env_file = Path(__file__).resolve().parent / ".env"
    if load_dotenv is not None and env_file.exists():
        load_dotenv(env_file)


def _positive_int_from_env(name: str, default: int) -> int:
    raw_value = os.getenv(name)
    if raw_value is None or not raw_value.strip():
        return default
    try:
        value = int(raw_value)
    except ValueError as exc:
        raise ValueError(f"{name} must be a positive integer.") from exc
    if value <= 0:
        raise ValueError(f"{name} must be a positive integer.")
    return value


def resolve_lan_settings(app) -> tuple[str, int, int]:
    """Resolve Waitress host, port, and thread settings for LAN demos."""
    host = os.getenv("LAN_HOST", "0.0.0.0").strip() or "0.0.0.0"
    default_port = int(app.config.get("APP_PORT", 5000))
    port = _positive_int_from_env("LAN_PORT", default_port)
    threads = _positive_int_from_env("LAN_THREADS", 8)
    return host, port, threads


def main() -> None:
    bootstrap_environment()
    app = create_app()
    host, port, threads = resolve_lan_settings(app)
    print(
        f"Serving supermarket system on http://{host}:{port} "
        f"with {threads} Waitress threads."
    )
    serve(app, host=host, port=port, threads=threads)


if __name__ == "__main__":
    main()
```

- [ ] **Step 5: Run focused tests to verify the implementation**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tests\unit\test_lan_startup.py tests\unit\test_db_session_threading.py -q
```

Expected: `5 passed`.

- [ ] **Step 6: Run lint for touched Python files**

Run:

```powershell
.\.venv\Scripts\ruff.exe check run_lan.py tests\unit\test_lan_startup.py tests\unit\test_db_session_threading.py
```

Expected: `All checks passed!`

- [ ] **Step 7: Commit LAN startup implementation**

Run:

```powershell
git add run_lan.py requirements.txt pyproject.toml tests/unit/test_lan_startup.py tests/unit/test_db_session_threading.py
git commit -m "feat: add Waitress LAN startup entry point"
```

Expected: commit succeeds with the new entry point, dependency metadata, and now-passing focused tests.

---

### Task 3: Document LAN Demo Configuration And Manual Acceptance

**Files:**
- Modify: `.env.example`
- Modify: `docs/operations.md`

- [ ] **Step 1: Add LAN demo settings to `.env.example`**

Update `.env.example` to this content:

```text
APP_ENV=development
APP_HOST=127.0.0.1
APP_PORT=5000
LAN_HOST=0.0.0.0
LAN_PORT=5000
LAN_THREADS=8
SECRET_KEY=replace-with-a-secure-secret
SQL_SERVER_HOST=localhost
SQL_SERVER_PORT=1433
SQL_SERVER_DATABASE=supermarket
SQL_SERVER_USERNAME=sa
SQL_SERVER_PASSWORD=change-me
SQL_SERVER_DRIVER=ODBC Driver 18 for SQL Server
SQL_SERVER_TRUST_SERVER_CERTIFICATE=true
SQL_SERVER_BACKUP_DIR=
LOG_DIR=logs
EXPORT_DIR=exports
MAINTENANCE_STATE_DIR=
MAINTENANCE_LOCK_STALE_MINUTES=120
```

- [ ] **Step 2: Update operation environment variables**

In `docs/operations.md`, replace the key environment variable list in section 2 with this list:

```markdown
关键环境变量如下：

- `APP_ENV`: 运行环境，默认 `development`
- `APP_HOST` / `APP_PORT`: Flask 开发启动入口 `run.py` 使用的监听地址和端口，默认仅本机访问
- `LAN_HOST` / `LAN_PORT`: 局域网演示入口 `run_lan.py` 使用的监听地址和端口，默认 `0.0.0.0:5000`
- `LAN_THREADS`: Waitress 线程数，默认 `8`，面向 2-5 台设备课程演示
- `SQL_SERVER_HOST` / `SQL_SERVER_PORT`: SQL Server 地址
- `SQL_SERVER_DATABASE`: 默认数据库名，当前约定为 `SupermarketDB`
- `SQL_SERVER_USERNAME` / `SQL_SERVER_PASSWORD`: 应用数据库账号
- `SQL_SERVER_DRIVER`: ODBC 驱动，当前默认 `ODBC Driver 18 for SQL Server`
- `EXPORT_DIR`: 报表、备份清单等导出目录
- `LOG_DIR`: 应用日志目录
```

- [ ] **Step 3: Update daily startup and health checks**

In `docs/operations.md`, replace the suggested application verification sequence in section 4 with this content:

```markdown
建议的应用验证顺序：

1. 执行自动化测试：`.\.venv\Scripts\python.exe -m pytest`
2. 执行 SQL Server 连通性探针：`.\.venv\Scripts\python.exe tests\sql_connection_probe.py`
3. 本机开发启动：`.\.venv\Scripts\python.exe run.py`
4. 局域网演示启动：`.\.venv\Scripts\python.exe run_lan.py`
5. 本机浏览器访问：`http://127.0.0.1:5000`
6. 同局域网设备访问：`http://<本机局域网IPv4地址>:5000`
7. 按 `specs/001-supermarket-system/quickstart.md` 逐项验证关键业务流

局域网演示目标为 2-5 台设备同时访问，不等同于正式生产压测。演示时 Flask 应用和 SQL Server 放在同一台 Windows 主机，其他设备只通过浏览器访问 Web 应用。
```

- [ ] **Step 4: Add LAN troubleshooting and database thread note**

Append this new section before the existing `## 10. 故障排查建议` heading:

```markdown
## 10. 局域网演示注意事项

课堂演示使用 `run_lan.py`，该入口通过 Waitress 监听 `LAN_HOST` / `LAN_PORT`。默认 `LAN_HOST=0.0.0.0` 表示接受局域网内访问；其他设备不能使用 `127.0.0.1`，必须使用主机的局域网 IPv4 地址。

若其他设备打不开页面，按以下顺序排查：

- 确认主机已执行 `.\.venv\Scripts\python.exe run_lan.py`
- 确认访问地址是 `http://<本机局域网IPv4地址>:5000`
- 确认访问设备和主机在同一局域网
- 确认 Windows 防火墙允许所选端口入站访问
- 确认 SQL Server 已启动且 `.env` 中数据库连接参数正确

Waitress 以多线程处理请求。应用层只共享 SQLAlchemy `Engine` 和 `sessionmaker`；每个请求通过 Flask `g` 获取独立 `Session`，并在请求结束时关闭。不得在全局变量中缓存 SQLAlchemy `Session` 或原始 pyodbc 连接。
```

Then rename the existing `## 10. 故障排查建议` heading to:

```markdown
## 11. 故障排查建议
```

- [ ] **Step 5: Verify documentation-only edits**

Run:

```powershell
rg -n "LAN_HOST|LAN_PORT|LAN_THREADS|run_lan.py|Waitress|请求.*Session" .env.example docs\operations.md
```

Expected: output includes all three LAN environment variables, the `run_lan.py` command, Waitress notes, and the request-scoped `Session` statement.

- [ ] **Step 6: Commit documentation updates**

Run:

```powershell
git add .env.example docs/operations.md
git commit -m "docs: document LAN demo startup"
```

Expected: commit succeeds with only `.env.example` and `docs/operations.md` staged.

---

### Task 4: Full Verification And Closeout

**Files:**
- Verify: `run_lan.py`
- Verify: `tests/unit/test_lan_startup.py`
- Verify: `tests/unit/test_db_session_threading.py`
- Verify: `.env.example`
- Verify: `docs/operations.md`
- Verify: `requirements.txt`
- Verify: `pyproject.toml`

- [ ] **Step 1: Run focused LAN tests**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tests\unit\test_lan_startup.py tests\unit\test_db_session_threading.py -q
```

Expected: `5 passed`.

- [ ] **Step 2: Run full automated regression**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Expected: all non-SQL-Server-smoke tests pass. Existing SQL Server migration smoke tests may skip when `PHASE22_MSSQL_URL` or an mssql `DATABASE_URL` is not configured.

- [ ] **Step 3: Run full lint**

Run:

```powershell
.\.venv\Scripts\ruff.exe check .
```

Expected: `All checks passed!`

- [ ] **Step 4: Smoke-test the LAN entry point import path without starting the server**

Run:

```powershell
.\.venv\Scripts\python.exe -c "import run_lan; print(run_lan.resolve_lan_settings(type('A', (), {'config': {'APP_PORT': 5000}})()))"
```

Expected:

```text
('0.0.0.0', 5000, 8)
```

- [ ] **Step 5: Record manual LAN acceptance instructions in the implementation summary**

When implementation completes, the final response must include this manual acceptance path:

```text
1. Start SQL Server on the host computer.
2. Run .\.venv\Scripts\python.exe run_lan.py.
3. Find the host LAN IPv4 address.
4. Open http://<host-lan-ip>:5000 from 2-5 devices on the same LAN.
5. Log in with different role accounts and open dashboard, POS, inventory, reports, and system pages as role permissions allow.
```

- [ ] **Step 6: Confirm only intended implementation files changed**

Run:

```powershell
git status --short
```

Expected: output shows no unstaged changes except unrelated pre-existing `tmp/` files. The LAN implementation commits from Tasks 1-3 should already contain the intended source, test, dependency, and documentation changes.

---

## Self-Review

Spec coverage:

- Waitress LAN startup entry point: Task 2.
- Existing `run.py` unchanged: Task 2 creates `run_lan.py` separately and never edits `run.py`.
- LAN host, port, and thread configuration: Tasks 1, 2, and 3.
- Request-scoped SQLAlchemy sessions under Waitress threads: Tasks 1 and 4.
- Documentation for LAN URL and manual acceptance: Task 3.
- Full regression and lint: Task 4.

Out of scope items intentionally not planned:

- SQL schema changes.
- Business logic changes.
- Formal load testing.
- Project directory restructuring.
- Changes under `作业提交/`.

Placeholder scan: the plan contains no unresolved work markers or unspecified implementation steps.
