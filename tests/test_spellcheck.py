from potodo_docs_priority import html_report
from potodo_docs_priority.html_report import build_sections, render_html
from potodo_docs_priority.spellcheck import SpellcheckReport, parse_log


def test_counts_words_by_resource_and_maps_temporary_paths():
    log = (
        "2026-01-01T12:00:00.123Z locales/pl/LC_MESSAGES/guide.po:41:blont\n"
        "locales/pl/LC_MESSAGES/guide.po:41:blont\n"
        "guide.po:42:drugi\n"
        "/tmp/tmpabc:12:palabra\n"
        "/tmp/tmpabc  ==  library/example.po\n"
    )
    assert parse_log(log) == {"guide.po": 2, "library/example.po": 1}


def test_spellcheck_penalty_is_applied_by_resource(tmp_path, monkeypatch):
    source = tmp_path / "Doc"
    source.mkdir()
    (source / "contents.rst").write_text("Docs\n====\n\n.. toctree::\n\n   guide\n")
    (source / "guide.rst").write_text("Guide\n=====\n")
    translations = tmp_path / "translations"
    translations.mkdir()
    (translations / "guide.po").write_text(
        'msgid "Source words"\nmsgstr "Poprawny tekst"\n'
    )
    stats = tmp_path / "stats/docs.python.org_2026-01-01"
    stats.mkdir(parents=True)
    (stats / "docs.python.org_2026-01-01.prefix-3.pages.json").write_text("[]")
    monkeypatch.setattr(html_report, "load_warnings", lambda language: {})
    url = "https://github.com/python/python-docs-pl/actions/runs/123/job/456"
    report = SpellcheckReport(parse_log("guide.po:41:blont\n"), url)
    section = build_sections(
        projects=["cpython"], language="pl", plausible_stats=tmp_path / "stats",
        cpython_source=tmp_path, cpython_translations=translations,
        packaging_source=tmp_path, packaging_translations=tmp_path,
        sphinx_source=tmp_path, sphinx_translations=tmp_path,
        snapshots=30, docs_version="3", spellcheck=report,
    )[0]
    assert section.items[0].spellcheck_status == "1 word"
    assert section.items[0].spellcheck_url == url
    assert url in render_html(section, "Priorities")
