import pytest

from database.database_connection_duckdb import DatabaseDuck
from main.html_parser import HTML_Parser
from main.html_processor import HTML_Processor
from main.requests import Requests


@pytest.fixture
def api_calls(monkeypatch):
    calls = []

    async def fake(self, ids):
        calls.extend(ids)
        return {i: [300, "27"] for i in ids if i != "gone"}

    monkeypatch.setattr(Requests, "find_duration_video", fake)
    return calls


def upload(db, user_id, events):
    html = "".join(
        '<div class="outer-cell mdl-cell mdl-cell--12-col mdl-shadow--2dp">'
        '<div class="content-cell mdl-cell mdl-cell--6-col mdl-typography--body-1">'
        f'<a href="https://www.youtube.com/watch?v={video}">t</a><a href="c">ch</a><br>{day} Jan 2026, 10:00:00</div></div>'
        for video, day in events
    )
    HTML_Processor(HTML_Parser(html, db, user_id).html_parser(), db, user_id)
    return db.con.execute("SELECT count(*) FROM watch_history WHERE user_id = ?", [user_id]).fetchone()[0]


def test_reupload_keeps_rewatches_without_duplicates(tmp_path, api_calls):
    db = DatabaseDuck(str(tmp_path / "t.duckdb"))
    assert upload(db, 1, [("a", 1)]) == 1
    newer = [("a", 1), ("a", 5), ("b", 6)]
    assert upload(db, 1, newer) == 3
    assert upload(db, 1, newer) == 3
    assert api_calls == ["a", "b"]


def test_second_user_gets_full_history(tmp_path, api_calls):
    db = DatabaseDuck(str(tmp_path / "t.duckdb"))
    events = [("a", 1), ("gone", 2)]
    assert upload(db, 1, events) == 2
    assert upload(db, 2, events) == 2


@pytest.mark.parametrize("text, seconds", [("PT5M", 300), ("P1DT2H", 93600), ("P0D", None), ("bad", None)])
def test_duration(text, seconds):
    assert Requests().duration_converter(text) == seconds
