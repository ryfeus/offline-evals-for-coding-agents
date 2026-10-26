"""Run the public CLI and read its HTML contract; never import application code."""
import os
import subprocess
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

from bs4 import BeautifulSoup

LOG = Path("/logs/verifier")


def run_report(dataset, filename):
    LOG.mkdir(parents=True, exist_ok=True)
    path = LOG / filename
    try:
        result = subprocess.run(
            [sys.executable, "-m", "report_app", "--month", "2026-03", "--output", str(path)],
            env={**os.environ, "REPORT_DATASET": dataset}, capture_output=True,
            text=True, timeout=30,
        )
    except subprocess.TimeoutExpired as error:
        raise AssertionError(f"Report CLI timed out for {dataset}") from error
    return result, path


def cents(text):
    value = Decimal(text.strip()) * 100
    assert value.is_finite() and value == value.to_integral_value(), "Invalid money amount"
    return int(value)


def read_report(path):
    try:
        soup = BeautifulSoup(path.read_text(), "html.parser")
        total = soup.select_one("#net-sales")
        rows = soup.select("#orders tbody tr")
        daily = soup.select("#daily-sales tbody tr")
        return {
            "total": cents(total.get_text()) if total else None,
            "orders": [
                [row.get("data-order-id"), row.select("td")[1].get_text().strip(),
                 cents(row.select("td")[2].get_text()), cents(row.select("td")[3].get_text())]
                for row in rows
            ],
            "daily": [[row.select("td")[0].get_text().strip(),
                       cents(row.select("td")[1].get_text())] for row in daily],
        }
    except (IndexError, ValueError, InvalidOperation) as error:
        raise AssertionError(f"Malformed report HTML: {path.name}: {error}") from error
