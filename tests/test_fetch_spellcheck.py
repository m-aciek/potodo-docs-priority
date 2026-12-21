import io
from unittest.mock import patch

from potodo_docs_priority import fetch_spellcheck


def test_downloads_public_report_and_dashboard_job_link(tmp_path, monkeypatch):
    page = (
        b'<tr><td data-label="language">Polish (pl)</td>'
        b'<td data-label="pospell"><a href="https://github.com/python/python-docs-pl/'
        b'actions/runs/123/job/456">2</a></td></tr>'
    )
    monkeypatch.setattr(fetch_spellcheck, "urlopen", lambda *a, **kw: io.BytesIO(page))
    with patch.object(
        fetch_spellcheck.subprocess, "check_output", return_value=b"bugs.po:41:patchy\n"
    ) as download:
        output = tmp_path / "pl.txt"
        assert fetch_spellcheck.download_report(output)
    download.assert_called_once_with(
        ["gh", "api", "repos/python/python-docs-pl/actions/jobs/456/logs"]
    )
    assert output.read_text() == (
        "# https://github.com/python/python-docs-pl/actions/runs/123/job/456\n"
        "bugs.po:41:patchy\n"
    )


def test_unavailable_or_incompatible_reports_remove_previous_file(tmp_path, monkeypatch):
    page = b'<tr><td data-label="language">Polish (pl)</td><td data-label="pospell">-</td></tr>'
    monkeypatch.setattr(fetch_spellcheck, "urlopen", lambda *a, **kw: io.BytesIO(page))
    output = tmp_path / "pl.txt"
    output.write_text("old report")
    assert not fetch_spellcheck.download_report(output)
    assert not output.exists()
