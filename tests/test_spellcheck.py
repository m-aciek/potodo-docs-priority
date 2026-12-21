import polib
import pytest

from potodo_docs_priority import lint_warnings
from potodo_docs_priority.html_report import (
    HtmlItem,
    HtmlMetrics,
    HtmlSection,
    build_sections,
    render_html,
)
from potodo_docs_priority.spellcheck import SpellcheckReport, entry_key, parse_log


def report_for(log):
    return SpellcheckReport(parse_log(log))


def test_spelling_counts_contextual_entries_once_across_all_checks(tmp_path):
    path = tmp_path / "guide.po"
    catalog = polib.POFile()
    catalog.extend(
        [
            polib.POEntry(
                msgctxt="button", msgid="Three source words", msgstr="blont"
            ),
            polib.POEntry(
                msgctxt="title", msgid="Three source words", msgstr="Poprawny tekst"
            ),
            polib.POEntry(msgid="Fuzzy entry", msgstr="blont", flags=["fuzzy"]),
        ]
    )
    catalog.save(str(path))
    entry = polib.pofile(str(path))[0]
    report = report_for(f"locales/pl/LC_MESSAGES/guide.po:{entry.linenum + 1}:blont")
    spelling = report.catalog(path, path.name)
    assert spelling.entries == {entry_key(entry)}
    result = lint_warnings.check_catalog(
        path,
        spelling_entries=spelling.entries,
        build_messages=frozenset({"Three source words"}),
    )
    assert result.incomplete_words == 6
    result = lint_warnings.check_catalog(path, spelling_entries=spelling.entries)
    assert result.incomplete_words == 3


def test_fixed_translation_and_changed_context_do_not_reuse_old_findings(tmp_path):
    path = tmp_path / "guide.po"
    path.write_text('msgctxt "title"\nmsgid "Source words"\nmsgstr "blont"\n')
    entry = polib.pofile(str(path))[0]
    report = report_for(f"guide.po:{entry.linenum + 1}:blont")
    path.write_text('msgctxt "title"\nmsgid "Source words"\nmsgstr "Poprawny"\n')
    assert not report.catalog(path, path.name).entries
    assert report.catalog(path, path.name).status == "unverified"


def test_layout_changes_keep_matching_findings_but_not_clean_coverage(tmp_path):
    path = tmp_path / "guide.po"
    path.write_text('msgid "Source words"\nmsgstr "blont"\n', encoding="utf-8")
    entry = polib.pofile(str(path))[0]
    report = report_for(f"guide.po:{entry.linenum + 1}:blont")
    path.write_text("# new comment\n" + path.read_text(), encoding="utf-8")
    assert not report.catalog(path, path.name).entries
    assert "unknown" in report.notice


def test_missing_report_and_unscanned_catalog_are_explicit(tmp_path):
    report = SpellcheckReport.load(tmp_path / "missing.txt")
    assert "unknown" in report.notice
    assert report.catalog(tmp_path / "missing.po", "missing.po").status == "not checked"


def test_html_status_is_informational_and_does_not_hide_table():
    item = HtmlItem(
        "guide",
        "Guide",
        None,
        HtmlMetrics(25, completion=40),
        spellcheck_url="https://example.test/run?a=1&b=2",
        spellcheck_status="matched, findings",
    )
    section = HtmlSection(
        "cpython", "Docs", (item,), spellcheck_notice="Checked <today>"
    )
    html = render_html(section, "Priorities")
    assert "Checked &lt;today&gt;" in html
    assert "spellcheck: matched, findings" in html
    assert 'href="https://example.test/run?a=1&amp;b=2"' in html
    assert '<table aria-label="Translation priorities">' in html


@pytest.mark.parametrize("available", [True, False])
def test_html_builder_uses_external_spelling_findings_without_running_checker(
    tmp_path, available
):
    source = tmp_path / "Doc"
    source.mkdir()
    (source / "contents.rst").write_text("Docs\n====\n\n.. toctree::\n\n   guide\n")
    (source / "guide.rst").write_text("Good one\n========\n\nBad three words\n")
    translations = tmp_path / "translations"
    translations.mkdir()
    path = translations / "guide.po"
    po = polib.POFile()
    po.extend(
        [
            polib.POEntry(msgid="Good one", msgstr="Poprawny tekst"),
            polib.POEntry(msgid="Bad three words", msgstr="blont"),
        ]
    )
    po.save(str(path))
    entry = polib.pofile(str(path))[1]
    report = tmp_path / "spellcheck.txt"
    url = "https://github.com/python/python-docs-pl/actions/runs/123/job/456"
    if available:
        report.write_text(f"# {url}\nguide.po:{entry.linenum + 1}:blont\n")
    stats = tmp_path / "stats/docs.python.org_2026-01-01"
    stats.mkdir(parents=True)
    (stats / "docs.python.org_2026-01-01.prefix-3.pages.json").write_text("[]")
    section = build_sections(
        projects=["cpython"],
        language="pl",
        plausible_stats=tmp_path,
        cpython_source=source,
        cpython_translations=translations,
        packaging_source=tmp_path,
        packaging_translations=tmp_path,
        sphinx_source=tmp_path,
        sphinx_translations=tmp_path,
        snapshots=30,
        docs_version="3",
        spellcheck_report=report,
    )[0]
    assert len(section.items) == 1
    assert section.items[0].metrics.completion == 40
    assert section.items[0].spellcheck_status == (
        "matched, findings" if available else "not checked"
    )
    assert section.items[0].spellcheck_url == (url if available else None)


def test_report_is_matched_entry_by_entry_despite_metadata_and_catalog_mismatch(
    tmp_path,
):
    path = tmp_path / "guide.po"
    po = polib.POFile()
    po.extend(
        [
            polib.POEntry(msgid="Three source words", msgstr="blont"),
            polib.POEntry(msgid="Fixed source words", msgstr="Poprawny"),
        ]
    )
    po.save(str(path))
    prepared = polib.pofile(str(path))
    prepared = polib.pofile(str(prepared))
    log = (
        f"/tmp/tmpabc:{prepared[0].linenum + 1}:blont\n"
        f"/tmp/tmpabc:{prepared[1].linenum + 1}:old\n"
        "/tmp/tmpabc  ==  guide.po\n"
    )
    spelling = report_for(log).catalog(path, path.name)
    assert spelling.entries == {entry_key(prepared[0])}
    result = lint_warnings.check_catalog(path, spelling_entries=spelling.entries)
    assert result.incomplete_words == 3
