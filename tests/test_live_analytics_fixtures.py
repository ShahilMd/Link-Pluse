"""Check safety boundaries and fixture truth without a PostgreSQL connection."""
from datetime import date
from unittest.mock import Mock

import pytest

from app.analytics import report_range
from scripts import verify_live_analytics_fixtures as fixtures


def test_temp_table_creation_never_targets_persistent_tables():
    db = Mock()
    db.scalar.return_value = True
    fixtures._temporary_tables(db)
    assert db.execute.call_count == len(fixtures._REQUIRED_COLUMNS)
    for call, table in zip(db.execute.call_args_list, fixtures._REQUIRED_COLUMNS):
        sql = str(call.args[0])
        assert sql == f"CREATE TEMP TABLE {table} ON COMMIT DROP AS SELECT * FROM {table} WITH NO DATA"
    assert db.scalar.call_count == len(fixtures._REQUIRED_COLUMNS)


def test_temp_shadow_verification_fails_closed():
    db = Mock()
    db.scalar.return_value = False
    with pytest.raises(AssertionError, match="temporary table shadowing failed"):
        fixtures._temporary_tables(db)


def test_seed_only_writes_to_temp_tables_and_contains_expected_counts():
    db = Mock()
    dates = report_range(date(2026, 11, 6), date(2026, 12, 5))
    fixtures._seed(db, dates)
    for call in db.execute.call_args_list:
        assert str(call.args[0]).strip().startswith("INSERT INTO pg_temp.")
    events = db.execute.call_args_list[2].args[1]
    clicks = [
        e for e in events
        if e["link_id"] in {1, 2, 3, 4, 8}
        and dates[2] <= e["when"] < dates[3]
        and e["action"] in {"none", "android_intent", "ios_interstitial"}
    ]
    assert len(clicks) == 30
    assert len([e for e in clicks if not e["bot"]]) == 29
    assert len([e for e in clicks if not e["bot"] and e["link_id"] in {1, 2, 3}]) == 27
