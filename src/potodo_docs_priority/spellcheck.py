"""Read Pospell's text output and match findings to local translations."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

import polib

EntryKey = tuple[str | None, str, str]
ANSI = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
TIMESTAMP = re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?Z\s+")
FINDING = re.compile(r"([^\s:]+):([0-9]+):(\S+)")
MAPPING = re.compile(r"(/tmp/tmp\S+)\s+==\s+(\S+\.po)")


def entry_key(entry: polib.POEntry) -> EntryKey:
    """Identify an entry independently of PO layout and source locations."""
    return entry.msgctxt, entry.msgid, entry.msgid_plural


@dataclass(frozen=True)
class Finding:
    line: int
    word: str
    temporary: bool = False


def parse_log(log: str) -> dict[str, set[Finding]]:
    """Parse ordinary PO paths and Spanish temporary paths mapped at the end."""
    lines = [
        TIMESTAMP.sub("", ANSI.sub("", line)).strip()
        for line in log.splitlines()
    ]
    paths = {}
    for line in lines:
        if match := MAPPING.fullmatch(line):
            paths[match[1]] = match[2]
    findings: dict[str, set[Finding]] = {}
    for line in lines:
        if not (match := FINDING.fullmatch(line)):
            continue
        path, number, word = match.groups()
        temporary = path in paths
        if temporary:
            path = paths[path]
        elif not path.endswith(".po"):
            continue
        if "/LC_MESSAGES/" in path:
            path = path.split("/LC_MESSAGES/", 1)[1]
        resource = PurePosixPath(path)
        if resource.is_absolute() or ".." in resource.parts or resource.suffix != ".po":
            continue
        findings.setdefault(resource.as_posix(), set()).add(
            Finding(int(number), word, temporary)
        )
    return findings


@dataclass(frozen=True)
class CatalogSpelling:
    """Matched findings for one local catalog."""

    entries: frozenset[EntryKey] = frozenset()
    status: str = "not checked"


@dataclass(frozen=True)
class SpellcheckReport:
    findings: dict[str, set[Finding]]
    url: str | None = None
    available: bool = True

    @classmethod
    def load(cls, path: Path) -> SpellcheckReport:
        """Read a downloaded job log, or mark the report unavailable."""
        if not path.is_file():
            return cls({}, available=False)
        log = path.read_text(encoding="utf-8-sig", errors="replace")
        first = log.splitlines()[0] if log else ""
        url = first[2:] if first.startswith("# https://github.com/") else None
        return cls(parse_log(log), url)

    @property
    def notice(self) -> str:
        if not self.available:
            return "Spellcheck unavailable; spelling readiness is unknown."
        return (
            "Spellcheck findings are matched by catalog, line and word. "
            "Log locations may differ from the current translation, so coverage "
            "and freshness are unknown."
        )

    def catalog(self, path: Path, resource: str) -> CatalogSpelling:
        """Match log locations only when the word is still in the translation."""
        findings = self.findings.get(resource)
        if not findings:
            return CatalogSpelling()
        catalog = polib.pofile(str(path))
        local = {entry_key(entry): entry for entry in catalog.translated_entries()}
        positions = {
            entry.linenum + 1: entry_key(entry) for entry in catalog.translated_entries()
        }
        temporary_positions = {}
        if any(finding.temporary for finding in findings):
            # The Spanish workflow saves a polib copy after clearing multiline
            # messages. Recreate its layout to interpret the temporary line numbers.
            prepared = polib.pofile(str(path))
            for entry in prepared:
                if "\n" in entry.msgid:
                    entry.msgstr = ""
            prepared = polib.pofile(str(prepared))
            temporary_positions = {
                entry.linenum + 1: entry_key(entry)
                for entry in prepared.translated_entries()
            }
        matches = set()
        for finding in findings:
            locations = temporary_positions if finding.temporary else positions
            key = locations.get(finding.line)
            entry = local.get(key) if key is not None else None
            if entry is not None and re.search(
                rf"(?<!\w){re.escape(finding.word)}(?!\w)", entry.msgstr, re.IGNORECASE
            ):
                matches.add(key)
        return CatalogSpelling(frozenset(matches), "matched" if matches else "unverified")
