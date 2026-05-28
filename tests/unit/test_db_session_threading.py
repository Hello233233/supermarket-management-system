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
