"""Independent black-box checks: expected values come only from cases.json."""
import json
from pathlib import Path

import pytest
from report_helpers import LOG, read_report, run_report

CASES = json.loads(Path(__file__).with_name("cases.json").read_text())


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["dataset"])
def test_business_result(case):
    name = case["dataset"]
    record = {"dataset": name, "expected": case, "actual": [], "checks": []}
    LOG.mkdir(parents=True, exist_ok=True)
    try:
        for attempt in range(2):
            result, path = run_report(name, f"{name}-{attempt}.html")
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
