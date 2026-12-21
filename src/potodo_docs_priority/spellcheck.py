"""Count Pospell findings by resource in GitHub Actions logs."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import PurePosixPath

ANSI = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
TIMESTAMP = re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?Z\s+")
FINDING = re.compile(r"([^\s:]+):([0-9]+):(\S+)")
MAPPING = re.compile(r"(/tmp/tmp\S+)\s+==\s+(\S+\.po)")


def parse_log(log: str) -> dict[str, int]:
    """Count distinct findings per PO, including mapped Spanish temporary files."""
    lines = [TIMESTAMP.sub("", ANSI.sub("", line)).strip() for line in log.splitlines()]
    paths = {match[1]: match[2] for line in lines if (match := MAPPING.fullmatch(line))}
    findings: dict[str, set[tuple[int, str]]] = {}
    for line in lines:
        if not (match := FINDING.fullmatch(line)):
            continue
        path, number, word = match.groups()
        path = paths.get(path, path)
        if "/LC_MESSAGES/" in path:
            path = path.split("/LC_MESSAGES/", 1)[1]
        resource = PurePosixPath(path)
        if resource.is_absolute() or ".." in resource.parts or resource.suffix != ".po":
            continue
        findings.setdefault(resource.as_posix(), set()).add((int(number), word))
    return {resource: len(words) for resource, words in findings.items()}


@dataclass(frozen=True)
class SpellcheckReport:
    words: dict[str, int]
    url: str | None = None
    available: bool = True

    @property
    def notice(self) -> str:
        if not self.available:
            return "Spellcheck unavailable; spelling readiness is unknown."
        return (
            "Each reported spelling word reduces its resource's readiness by one word. "
            "Log coverage and freshness are unknown."
        )
