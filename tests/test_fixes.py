import pytest
from flask import Flask

from database.database_connection_duckdb import DatabaseDuck
from main.timestamps import parse_timestamp
from queries.base_queries import BaseQueries
from utils import codes


@pytest.mark.parametrize("text, local, utc", [
    ("2 Jan 2026, 19:40:32 ULAT", "2026-01-02 19:40:32", "2026-01-02 11:40:32"),
    ("Jan 2, 2026, 7:40:32\u202fPM GMT+08:00", "2026-01-02 19:40:32", "2026-01-02 11:40:32"),
    ("2 Jul 2026, 12:40:32 BST", "2026-07-02 12:40:32", "2026-07-02 11:40:32"),
    ("Jan 2, 2026, 7:40:32 PM", "2026-01-02 19:40:32", "2026-01-02 19:40:32"),
])
def test_timestamps(text, local, utc):
    assert parse_timestamp(text) == (local, utc)


def test_date_range_includes_last_day(tmp_path):
    db = DatabaseDuck(str(tmp_path / "t.duckdb"))
    stamp = "2026-01-31 23:00:00"
    queries = BaseQueries(db, 1)
    queries.insert_history([(1, "u", "n", "video", "Music", 5, "c", "c", stamp, stamp)])
    assert len(queries.date_range_handler("2026-01-01", "2026-01-31", as_dataframe=True)) == 1


def test_code_is_limited_to_five_attempts():
    app = Flask(__name__)
    app.secret_key = "test"
    with app.app_context():
        codes.save_code("k", "a@b.co", "123456")
        assert codes.cooldown_left("k") > 0
        for _ in range(5):
            assert codes.check_code("k", "000000") == (None, "Incorrect code.")
        assert codes.check_code("k", "123456")[0] is None


def test_bulk_insert_ignores_duplicates_within_one_upload(tmp_path):
    db = DatabaseDuck(str(tmp_path / "t.duckdb"))
    stamp = "2026-01-31 23:00:00"
    row = (1, "u", "n", "video", "Music", 5, "c", "c", stamp, stamp)
    queries = BaseQueries(db, 1)
    queries.insert_history([row, row])
    queries.insert_history([row])
    assert db.con.execute("SELECT count(*) FROM watch_history").fetchone()[0] == 1
