"""Read spellcheck job logs linked by the translation dashboard."""

import logging
import re
import subprocess
from functools import cache
from html import unescape
from urllib.request import urlopen

from .spellcheck import SpellcheckReport, parse_log

JOB_URL = re.compile(
    r"https://github\.com/([\w.-]+/[\w.-]+)/actions/runs/\d+/job/(\d+)"
)


def spellcheck_log_url(page: str, language: str) -> str | None:
    """Find the language's Pospell job in the dashboard's build details."""
    for row in re.findall(r"<tr\b[^>]*>(.*?)</tr>", page, re.DOTALL | re.IGNORECASE):
        if not re.search(
            rf'<td\b[^>]*data-label="language"[^>]*>\s*[^<]*\({re.escape(language)}\)\s*</td>',
            row,
        ):
            continue
        link = re.search(
            r'<td\b[^>]*data-label="pospell"[^>]*>\s*<a\b[^>]*href="([^"]+)"', row
        )
        return unescape(link[1]) if link else None
    return None


@cache
def dashboard_details() -> str:
    """Fetch the dashboard once for all languages in this build."""
    with urlopen(
        "https://translations.python.org/build-details.html", timeout=60
    ) as response:
        return response.read().decode("utf-8")


@cache
def fetch_report(language: str) -> SpellcheckReport:
    """Read the job log directly into memory for the requested language."""
    try:
        page = dashboard_details()
    except (OSError, UnicodeError) as error:
        logging.warning("Spellcheck dashboard unavailable for %s: %s", language, error)
        return SpellcheckReport({}, available=False)
    url = spellcheck_log_url(page, language)
    if not url or not (job := JOB_URL.fullmatch(url)):
        logging.warning("No spellcheck job link available for %s", language)
        return SpellcheckReport({}, available=False)
    try:
        log = subprocess.check_output(
            [
                "gh",
                "api",
                "--allow-escape-sequences",
                f"repos/{job[1]}/actions/jobs/{job[2]}/logs",
            ]
        ).decode("utf-8-sig", errors="replace")
    except (OSError, subprocess.CalledProcessError) as error:
        logging.warning("Spellcheck log unavailable for %s: %s", language, error)
        return SpellcheckReport({}, url, available=False)
    return SpellcheckReport(parse_log(log), url)
