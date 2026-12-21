"""Download the spellcheck job log linked by the translation dashboard."""

import argparse
import logging
import re
import subprocess
from html import unescape
from pathlib import Path
from urllib.request import urlopen

JOB_URL = re.compile(
    r"https://github\.com/([\w.-]+/[\w.-]+)/actions/runs/\d+/job/(\d+)"
)


def spellcheck_log_url(page: str, language: str) -> str | None:
    """Find the language's pospell job in the dashboard's build details."""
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


def download_report(output: Path, language: str = "pl") -> bool:
    """Save the job's text log with its dashboard link on the first line."""
    output.unlink(missing_ok=True)
    with urlopen(
        "https://translations.python.org/build-details.html", timeout=60
    ) as response:
        url = spellcheck_log_url(response.read().decode("utf-8"), language)
    if not url or not (job := JOB_URL.fullmatch(url)):
        logging.warning("No spellcheck job link available for %s", language)
        return False
    log = subprocess.check_output(
        ["gh", "api", f"repos/{job[1]}/actions/jobs/{job[2]}/logs"]
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(f"# {url}\n".encode() + log)
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--language", default="pl")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    download_report(args.output, args.language)


if __name__ == "__main__":
    main()
