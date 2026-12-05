"""Read-only verifier diagnostics must be actionable without leaking values."""
from unittest.mock import Mock

from fastapi import HTTPException
from sqlalchemy.exc import ProgrammingError

from scripts import verify_live_analytics as verifier


def test_missing_schema_is_reported_without_issuing_data_queries(capsys):
    db = Mock()
    db.scalar.return_value = True

    def columns(query, params=None):
        if params is None:
            return ["20261123_05"]
        table = params["table_name"]
        if table == "campaigns":
            return []
        if table == "short_links":
            return verifier._REQUIRED_COLUMNS[table] - {"status"}
        return verifier._REQUIRED_COLUMNS[table]

    db.scalars.side_effect = columns
    assert verifier._preflight_schema(db) is False
    output = capsys.readouterr().out
    assert "Database revision: 20261123_05" in output
    assert "missing table: campaigns" in output
    assert "missing column: short_links.status" in output


def test_complete_schema_passes(capsys):
    db = Mock()
    db.scalar.return_value = True
    db.scalars.side_effect = lambda query, params=None: (
        [verifier._EXPECTED_REVISION] if params is None
        else verifier._REQUIRED_COLUMNS[params["table_name"]]
    )
    assert verifier._preflight_schema(db) is True
    assert "PASS: required resource tables and columns exist" in capsys.readouterr().out


def test_safe_error_details_unwraps_route_error():
    class FakeDatabaseError(Exception):
        sqlstate = "42P01"

    original = FakeDatabaseError("postgresql://user:private-password@example.test/db")
    wrapped = ProgrammingError("SELECT private_value", {"secret": "private"}, original)
    route = HTTPException(503, "Could not load analytics.")
    route.__context__ = wrapped
    output = "\n".join(verifier._safe_error_details(route))
    assert "HTTP status: 503" in output
    assert "PostgreSQL SQLSTATE: 42P01" in output
    assert "Undefined table" in output
    assert "private" not in output
    assert "postgresql://" not in output
