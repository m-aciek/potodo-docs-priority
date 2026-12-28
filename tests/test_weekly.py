import json
from io import BytesIO

import pytest

from potodo_docs_priority import pages, weekly
from potodo_docs_priority.html_report import HtmlItem, HtmlMetrics, HtmlSection
from potodo_docs_priority.languages import Language


def test_selection_uses_first_cpython_resource(tmp_path):
    first = HtmlItem("tutorial/index", "Samouczek", None, HtmlMetrics(95))
    second = HtmlItem("library/foo", "Biblioteka", None, HtmlMetrics(80))
    weekly.write_weekly_selection(
        tmp_path,
        (
            HtmlSection("sphinx", "Sphinx", (second,)),
            HtmlSection("cpython", "CPython", (first, second)),
        ),
    )
    assert json.loads((tmp_path / "weekly.json").read_text()) == {
        "title": "Samouczek",
        "resource": "tutorial/index",
        "priority": 95,
    }


def test_pages_publishes_selection_only_for_polish(tmp_path, monkeypatch):
    item = HtmlItem("tutorial/index", "Samouczek", None, HtmlMetrics(95))
    monkeypatch.setattr(
        pages,
        "get_languages",
        lambda _: (
            Language("pl", "Polish", None, False),
            Language("fr", "French", None, False),
        ),
    )
    monkeypatch.setattr(pages, "release_branches", lambda: ("main",))
    monkeypatch.setattr(
        pages,
        "language_sections",
        lambda *args, **kwargs: (HtmlSection("cpython", "CPython", (item,)),),
    )
    monkeypatch.setattr("sys.argv", ["pages", "--output", str(tmp_path)])
    pages.main()
    assert (
        json.loads((tmp_path / "pl/weekly.json").read_text())["resource"]
        == "tutorial/index"
    )
    assert not (tmp_path / "fr/weekly.json").exists()


@pytest.mark.parametrize(
    "sections",
    [(), (HtmlSection("cpython", "CPython", (), "Unavailable"),)],
)
def test_unavailable_selection_clears_previous_result(tmp_path, sections):
    (tmp_path / "weekly.json").write_text('{"title": "Old"}')
    weekly.write_weekly_selection(tmp_path, sections)
    assert json.loads((tmp_path / "weekly.json").read_text()) is None


def test_discord_message_links_report_and_disables_mentions():
    message = weekly.discord_message(
        {"title": "Samouczek @everyone", "resource": "tutorial/index", "priority": 95}
    )
    assert "Rozdział na tydzień" in message["content"]
    assert "tutorial/index" in message["content"]
    assert weekly.REPORT_URL in message["content"]
    assert message["allowed_mentions"] == {"parse": []}


@pytest.mark.parametrize("selection", [None, {}, {"title": "x", "resource": "y"}])
def test_invalid_selection_is_not_announced(selection):
    with pytest.raises(ValueError):
        weekly.discord_message(selection)


def test_send_posts_only_after_reading_selection(monkeypatch):
    calls = []

    def open_url(request, **kwargs):
        calls.append(request)
        if isinstance(request, str):
            return BytesIO(b'{"title":"Test","resource":"test","priority":42}')
        return BytesIO()

    monkeypatch.setattr(weekly, "urlopen", open_url)
    monkeypatch.setattr(
        weekly.os, "environ", {"DISCORD_WEBHOOK_URL": "https://example.com/hook"}
    )
    monkeypatch.setattr("sys.argv", ["weekly", "--send"])
    weekly.main()
    assert calls[0] == weekly.SELECTION_URL
    assert calls[1].get_method() == "POST"
    assert json.loads(calls[1].data) == weekly.discord_message(
        {"title": "Test", "resource": "test", "priority": 42}
    )


def test_preview_never_posts(monkeypatch, capsys):
    calls = []

    def open_url(url, **kwargs):
        calls.append(url)
        return BytesIO(b'{"title":"Test","resource":"test","priority":42}')

    monkeypatch.setattr(weekly, "urlopen", open_url)
    monkeypatch.setattr("sys.argv", ["weekly"])
    weekly.main()
    assert calls == [weekly.SELECTION_URL]
    assert "Test" in capsys.readouterr().out


def test_empty_selection_never_posts(monkeypatch):
    calls = []

    def open_url(url, **kwargs):
        calls.append(url)
        return BytesIO(b"null")

    monkeypatch.setattr(weekly, "urlopen", open_url)
    monkeypatch.setattr("sys.argv", ["weekly", "--send"])
    with pytest.raises(SystemExit, match="No CPython resource"):
        weekly.main()
    assert calls == [weekly.SELECTION_URL]
