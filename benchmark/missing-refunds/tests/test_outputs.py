"""Independent black-box checks: expected values come only from cases.json."""
import json
import os
import subprocess
import sys
from decimal import Decimal
from pathlib import Path

import pytest
from bs4 import BeautifulSoup

CASES = json.loads(Path(__file__).with_name("cases.json").read_text())
LOG = Path("/logs/verifier")


def cents(text):
    return int(Decimal(text.strip()) * 100)


def read_report(path):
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


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["dataset"])
def test_business_result(case):
    name = case["dataset"]
    record = {"dataset": name, "expected": case, "actual": [], "checks": []}
    LOG.mkdir(parents=True, exist_ok=True)
    try:
        for attempt in range(2):
            path = LOG / f"{name}-{attempt}.html"
            result = subprocess.run(
                [sys.executable, "-m", "report_app", "--month", "2026-03", "--output", str(path)],
                env={**os.environ, "REPORT_DATASET": name}, capture_output=True,
                text=True, timeout=30,
            )
            record["checks"].append({"name": "smoke", "expected": True,
                                     "actual": result.returncode == 0 and path.exists()})
            record["stderr"] = result.stderr
            assert result.returncode == 0 and path.exists(), result.stderr
            actual = read_report(path)
            record["actual"].append(actual)
        checks = {"total": actual["total"] == case["total"],
                  "orders": actual["orders"] == case["orders"],
                  "repeatable": record["actual"][0] == record["actual"][1]}
        if "daily" in case:
            checks["daily"] = actual["daily"] == case["daily"]
            checks["daily_sum"] = sum(row[1] for row in actual["daily"]) == actual["total"]
        record["checks"].extend({"name": key, "expected": True, "actual": value}
                                for key, value in checks.items())
        record["functional_pass"] = all(checks.values())
        assert all(checks.values()), json.dumps(record, ensure_ascii=False, indent=2)
    finally:
        record.setdefault("functional_pass", False)
        (LOG / f"{name}.json").write_text(json.dumps(record, ensure_ascii=False, indent=2))
