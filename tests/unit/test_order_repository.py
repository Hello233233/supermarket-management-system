from __future__ import annotations

from sqlalchemy.dialects import mssql

from app.repositories.order_repository import OrderRepository


class CapturingSession:
    def __init__(self) -> None:
        self.statement = None

    def scalar(self, statement):
        self.statement = statement
        return None


def test_get_by_id_for_update_uses_sql_server_update_lock_hint() -> None:
    session = CapturingSession()
    repository = OrderRepository(session)

    repository.get_by_id_for_update("ORD-LOCK")

    assert session.statement is not None
    compiled = str(session.statement.compile(dialect=mssql.dialect()))
    assert "WITH (UPDLOCK, HOLDLOCK, ROWLOCK)" in compiled
    assert session.statement.get_execution_options()["populate_existing"] is True
