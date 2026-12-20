"""Download the public spelling report published by the dashboard."""

import argparse
import json
import logging
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen


def download_report(output: Path) -> bool:
    """Keep the complete public report; match its entries only when reading POs."""
    output.unlink(missing_ok=True)
    try:
        with urlopen(
            "https://translations.python.org/spellcheck-pl.json", timeout=60
        ) as response:
            report_bytes = response.read()
    except HTTPError as error:
        if error.code != 404:
            raise
        report_bytes = b"null"
    report = json.loads(report_bytes)
    if (
        not isinstance(report, dict)
        or report.get("schema_version") != 1
        or report.get("status") != "complete"
    ):
        logging.warning("No complete spellcheck report available")
        return False
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(report_bytes)
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    download_report(args.output)


if __name__ == "__main__":
    main()
