from unittest.mock import patch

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
        ["gh", "api", "repos/python/python-docs-pl/actions/jobs/456/logs"]
    )
    assert report.words == {"bugs.po": 1}
    assert report.url == "https://github.com/python/python-docs-pl/actions/runs/123/job/456"


def test_missing_job_is_unavailable(monkeypatch):
    page = '<tr><td data-label="language">Polish (pl)</td><td data-label="pospell">-</td></tr>'
    monkeypatch.setattr(fetch_spellcheck, "dashboard_details", lambda: page)
    fetch_spellcheck.fetch_report.cache_clear()
    assert not fetch_spellcheck.fetch_report("pl").available
    fetch_spellcheck.fetch_report.cache_clear()
