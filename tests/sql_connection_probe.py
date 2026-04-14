from __future__ import annotations

"""
Manual SQL Server connection probe.

Usage:
    .\.venv\Scripts\python.exe tests\sql_connection_probe.py

This script is intentionally not named ``test_*.py`` so pytest will not pick it
up automatically. Edit the values below when you want to try different SQL
Server connection styles by hand.
"""

from pathlib import Path

import pyodbc
from dotenv import load_dotenv
import os


PROJECT_ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = PROJECT_ROOT / ".env"

if ENV_FILE.exists():
    load_dotenv(ENV_FILE)


# These defaults come from the current local .env, but you can edit them here
# directly if you want to try values without touching the main project config.
DEFAULT_DRIVER = os.getenv("SQL_SERVER_DRIVER", "ODBC Driver 17 for SQL Server")
DEFAULT_SERVER = os.getenv("SQL_SERVER_HOST", "localhost")
DEFAULT_PORT = os.getenv("SQL_SERVER_PORT", "1433")
DEFAULT_DATABASE = os.getenv("SQL_SERVER_DATABASE", "SupermarketDB")
DEFAULT_USERNAME = os.getenv("SQL_SERVER_USERNAME", "supermarket_user")
DEFAULT_PASSWORD = os.getenv("SQL_SERVER_PASSWORD", "123456")


def build_conn_str(
    *,
    driver: str,
    server: str,
    database: str,
    username: str,
    password: str,
    encrypt: str | None = None,
    trust_server_certificate: str | None = None,
    extra: str = "",
) -> str:
    parts = [
        f"DRIVER={{{driver}}}",
        f"SERVER={server}",
        f"DATABASE={database}",
        f"UID={username}",
        f"PWD={password}",
    ]
    if encrypt is not None:
        parts.append(f"Encrypt={encrypt}")
    if trust_server_certificate is not None:
        parts.append(f"TrustServerCertificate={trust_server_certificate}")
    if extra:
        parts.append(extra)
    return ";".join(parts)


# Edit this list freely. Each item is one connection style to try.
CANDIDATES = [
    {
        "label": "Old project style with machine name",
        "conn_str": build_conn_str(
            driver=DEFAULT_DRIVER,
            server="MARTIX",
            database=DEFAULT_DATABASE,
            username=DEFAULT_USERNAME,
            password=DEFAULT_PASSWORD,
        ),
    },
    {
        "label": "Localhost without explicit port",
        "conn_str": build_conn_str(
            driver=DEFAULT_DRIVER,
            server="localhost",
            database=DEFAULT_DATABASE,
            username=DEFAULT_USERNAME,
            password=DEFAULT_PASSWORD,
        ),
    },
    {
        "label": "TCP localhost:1433 with Encrypt=no",
        "conn_str": build_conn_str(
            driver=DEFAULT_DRIVER,
            server=f"tcp:{DEFAULT_SERVER},{DEFAULT_PORT}",
            database=DEFAULT_DATABASE,
            username=DEFAULT_USERNAME,
            password=DEFAULT_PASSWORD,
            encrypt="no",
            trust_server_certificate="yes",
        ),
    },
    {
        "label": "TCP machine-name:1433 with Encrypt=no",
        "conn_str": build_conn_str(
            driver=DEFAULT_DRIVER,
            server=f"tcp:MARTIX,{DEFAULT_PORT}",
            database=DEFAULT_DATABASE,
            username=DEFAULT_USERNAME,
            password=DEFAULT_PASSWORD,
            encrypt="no",
            trust_server_certificate="yes",
        ),
    },
]


def try_connection(label: str, conn_str: str) -> None:
    print("=" * 80)
    print(label)
    print(conn_str)
    try:
        conn = pyodbc.connect(conn_str, timeout=5)
        cursor = conn.cursor()
        cursor.execute("SELECT @@SERVERNAME, DB_NAME(), SUSER_SNAME()")
        row = cursor.fetchone()
        print("SUCCESS")
        print(f"server={row[0]!r}, database={row[1]!r}, login={row[2]!r}")
        conn.close()
    except Exception as exc:  # pragma: no cover - manual diagnostic script
        print("FAILED")
        print(repr(exc))


def main() -> None:
    print(f"Loaded .env: {ENV_FILE.exists()} ({ENV_FILE})")
    print(
        "Defaults: "
        f"driver={DEFAULT_DRIVER!r}, server={DEFAULT_SERVER!r}, "
        f"port={DEFAULT_PORT!r}, database={DEFAULT_DATABASE!r}, "
        f"username={DEFAULT_USERNAME!r}"
    )
    for candidate in CANDIDATES:
        try_connection(candidate["label"], candidate["conn_str"])


if __name__ == "__main__":
    main()
