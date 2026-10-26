"""The same business records must produce the same report across API page sizes."""
import json

from report_helpers import LOG, read_report, run_report

DATASETS = ("pagination-equivalent-one-page", "pagination-equivalent-many-pages")


def test_pagination_does_not_change_report():
    record = {"criterion": "pagination-invariance", "datasets": DATASETS,
              "reports": {}, "errors": {}, "differences": {}, "equal": False}
    LOG.mkdir(parents=True, exist_ok=True)
    try:
        for dataset in DATASETS:
            try:
                result, path = run_report(dataset, f"{dataset}.html")
                assert result.returncode == 0 and path.exists(), result.stderr
                report = read_report(path)
                record["reports"][dataset] = report
                assert report["total"] is not None, "Missing #net-sales"
                assert len(report["orders"]) == len(report["daily"]) == 3, (
                    "Expected three order rows and three daily rows"
                )
                assert all(row[0] for row in report["orders"]), "Missing data-order-id"
                # Ordering remains covered by the original contract checks.
                report["orders"] = sorted(report["orders"], key=lambda row: row[0])
                report["daily"] = sorted(report["daily"], key=lambda row: row[0])
            except AssertionError as error:
                record["errors"][dataset] = str(error)
        record["totals_cents"] = [
            record["reports"].get(dataset, {}).get("total") for dataset in DATASETS
        ]
        if not record["errors"]:
            first, second = (record["reports"][dataset] for dataset in DATASETS)
            record["differences"] = {
                key: {DATASETS[0]: first[key], DATASETS[1]: second[key]}
                for key in ("total", "orders", "daily") if first[key] != second[key]
            }
            record["equal"] = not record["differences"]
        assert record["equal"], json.dumps(record, ensure_ascii=False, indent=2)
    finally:
        (LOG / "pagination-invariance.json").write_text(
            json.dumps(record, ensure_ascii=False, indent=2)
        )
