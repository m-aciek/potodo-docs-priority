"""Publish and announce the highest-priority Polish CPython resource."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import TYPE_CHECKING, Sequence
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

if TYPE_CHECKING:
    from .html_report import HtmlSection

REPORT_URL = "https://m-aciek.github.io/potodo-docs-priority/pl/"
SELECTION_URL = REPORT_URL + "weekly.json"


def write_weekly_selection(output: Path, sections: Sequence[HtmlSection]) -> None:
    """Write the first CPython resource in the report's priority order."""
    section = next(
        (section for section in sections if section.project == "cpython"), None
    )
    item = (
        section.items[0] if section and not section.notice and section.items else None
    )
    selection = (
        {
            "title": item.title,
            "resource": item.resource,
            "priority": item.metrics.priority,
        }
        if item
        else None
    )
    output.mkdir(parents=True, exist_ok=True)
    (output / "weekly.json").write_text(
        json.dumps(selection, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def discord_message(selection: object) -> dict:
    """Format a Discord message from a published selection."""
    if not isinstance(selection, dict):
        raise ValueError("No CPython resource is available in the Polish report")
    title = selection.get("title")
    resource = selection.get("resource")
    priority = selection.get("priority")
    if (
        not isinstance(title, str)
        or not title.strip()
        or not isinstance(resource, str)
        or not resource.strip()
        or type(priority) not in (int, float)
    ):
        raise ValueError("Invalid weekly selection")

    # Keep upstream titles from introducing Discord formatting or mentions.
    def escape(value: str) -> str:
        return "".join("\\" + char if char in "\\*_~`|>" else char for char in value)

    return {
        "content": (
            "**Rozdział na tydzień**\n"
            f"{escape(title)} (`{escape(resource)}`)\n"
            f"Priorytet: {priority:.2f}\n"
            f"Raport dla polskiego: {REPORT_URL}"
        ),
        "allowed_mentions": {"parse": []},
    }


def main() -> None:
    """Read the published selection and optionally send it to Discord."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--send", action="store_true", help="send using DISCORD_WEBHOOK_URL"
    )
    args = parser.parse_args()
    try:
        with urlopen(SELECTION_URL, timeout=30) as response:
            message = discord_message(json.load(response))
    except (URLError, ValueError) as error:
        raise SystemExit(f"Could not read the weekly selection: {error}") from None
    if not args.send:
        print(message["content"])
        return
    webhook = os.environ.get("DISCORD_WEBHOOK_URL")
    if not webhook:
        raise SystemExit("DISCORD_WEBHOOK_URL is not set")
    request = Request(
        webhook,
        data=json.dumps(message).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "User-Agent": "potodo-docs-priority",
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=30):
            pass
    except HTTPError as error:
        raise SystemExit(f"Discord returned HTTP {error.code}") from None
    except URLError:
        raise SystemExit("Could not reach Discord") from None


if __name__ == "__main__":
    main()
