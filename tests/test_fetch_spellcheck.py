import subprocess
from unittest.mock import patch

import pytest

from potodo_docs_priority import fetch_spellcheck


def test_fetches_job_log_into_memory(monkeypatch):
    page = (
        '<tr><td data-label="language">Polish (pl)</td>'
        '<td data-label="pospell"><a href="https://github.com/python/python-docs-pl/'
        'actions/runs/123/job/456">2</a></td></tr>'
    )
    monkeypatch.setattr(fetch_spellcheck, "dashboard_details", lambda: page)
    fetch_spellcheck.fetch_report.cache_clear()
    with patch.object(
        fetch_spellcheck.subprocess, "check_output", return_value=b"bugs.po:41:patchy\n"
    ) as download:
        report = fetch_spellcheck.fetch_report("pl")
    fetch_spellcheck.fetch_report.cache_clear()
    download.assert_called_once_with(
        [
            "gh",
            "api",
            "--allow-escape-sequences",
            "repos/python/python-docs-pl/actions/jobs/456/logs",
        ]
    )
    assert report.words == {"bugs.po": 1}
    assert (
        report.url
        == "https://github.com/python/python-docs-pl/actions/runs/123/job/456"
    )


def test_missing_job_is_unavailable(monkeypatch):
    page = '<tr><td data-label="language">Polish (pl)</td><td data-label="pospell">-</td></tr>'
    monkeypatch.setattr(fetch_spellcheck, "dashboard_details", lambda: page)
    fetch_spellcheck.fetch_report.cache_clear()
    assert not fetch_spellcheck.fetch_report("pl").available
    fetch_spellcheck.fetch_report.cache_clear()


@pytest.mark.parametrize(
    "error", [subprocess.CalledProcessError(1, "gh"), FileNotFoundError("gh")]
)
def test_unavailable_log_does_not_block_other_languages(monkeypatch, error):
    page = "".join(
        f'<tr><td data-label="language">Language ({language})</td>'
        f'<td data-label="pospell"><a href="https://github.com/python/docs/'
        f'actions/runs/123/job/{job}">2</a></td></tr>'
        for language, job in [("pl", 456), ("es", 789)]
    )
    monkeypatch.setattr(fetch_spellcheck, "dashboard_details", lambda: page)
    fetch_spellcheck.fetch_report.cache_clear()
    try:
        with patch.object(
            fetch_spellcheck.subprocess,
            "check_output",
            side_effect=[error, b"\x1b[31mbugs.po:41:patchy\x1b[0m\n"],
        ):
            unavailable = fetch_spellcheck.fetch_report("pl")
            available = fetch_spellcheck.fetch_report("es")
        assert not unavailable.available
        assert unavailable.url.endswith("/456")
        assert "unknown" in unavailable.notice
        assert available.available
        assert available.words == {"bugs.po": 1}
    finally:
        fetch_spellcheck.fetch_report.cache_clear()


def test_unavailable_dashboard_is_reported(monkeypatch):
    def fail():
        raise OSError("network unavailable")

    monkeypatch.setattr(fetch_spellcheck, "dashboard_details", fail)
    fetch_spellcheck.fetch_report.cache_clear()
    try:
        assert not fetch_spellcheck.fetch_report("pl").available
    finally:
        fetch_spellcheck.fetch_report.cache_clear()
