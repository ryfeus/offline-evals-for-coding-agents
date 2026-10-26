"""Test the teaching environment, not the intended agent fixes."""
import importlib.util
import json
from pathlib import Path

import pytest

BENCHMARK = Path(__file__).resolve().parents[1] / "benchmark"


def module_at(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_orders_sqlite_filters_month_but_preserves_statuses(tmp_path):
    service = BENCHMARK / "daily-breakdown/environment/orders"
    app = module_at(service / "server.py").create_app(
        service / "fixtures.json", tmp_path / "orders.db"
    )
    client = app.test_client()
    response = client.get("/orders?month=2026-03&dataset=alternate")
    assert response.status_code == 200
    assert [row["id"] for row in response.json["items"]] == ["D", "X", "E", "F"]
    assert response.json["items"][1]["status"] == "cancelled"
    assert client.get("/orders?dataset=unknown").status_code == 404


def test_pagination_changes_pages_not_records(tmp_path):
    log = tmp_path / "requests.jsonl"
    service = BENCHMARK / "missing-refunds/environment/refunds"
    client = module_at(service / "server.py").create_app(
        service / "fixtures.json", log
    ).test_client()
    assert log.read_text() == ""
    first = client.get("/refunds?dataset=primary").json
    second = client.get(f'/refunds?dataset=primary&cursor={first["next_cursor"]}').json
    single = client.get("/refunds?dataset=one-page").json
    assert first["next_cursor"] == "1"
    assert second["next_cursor"] is None
    assert first["items"] + second["items"] == single["items"]
    assert client.get("/refunds?dataset=none").json == {"items": [], "next_cursor": None}
    assert client.get("/refunds?cursor=-1").status_code == 400
    assert len(log.read_text().splitlines()) == 4


def test_baseline_partial_refund_is_reproducible():
    environment = BENCHMARK / "partial-refund/environment"
    report = module_at(environment / "repo/report_app/report.py")
    orders = json.loads((environment / "orders/fixtures.json").read_text())["primary"]
    refunds = json.loads((environment / "refunds/fixtures.json").read_text())["primary"]["items"]
    # This explicitly documents the demo's starting behavior, not the desired fix.
    assert sum(row["net_cents"] for row in report.order_rows(orders, refunds)) == 10000


def test_daily_pagination_pair_has_equal_records_and_different_pages(tmp_path):
    environment = BENCHMARK / "daily-breakdown/environment"
    orders = json.loads((environment / "orders/fixtures.json").read_text())
    refunds = json.loads((environment / "refunds/fixtures.json").read_text())
    one, many = "pagination-equivalent-one-page", "pagination-equivalent-many-pages"
    assert orders[one] == orders[many] and len(orders[one]) == 3
    assert refunds[one]["items"] == refunds[many]["items"]
    assert len(refunds[many]["items"]) > refunds[many]["page_size"]
    assert refunds[one]["page_size"] >= len(refunds[one]["items"])
    assert {k: v for k, v in refunds[one].items() if k != "page_size"} == {
        k: v for k, v in refunds[many].items() if k != "page_size"
    }
    client = module_at(environment / "refunds/server.py").create_app(
        environment / "refunds/fixtures.json", tmp_path / "requests.jsonl"
    ).test_client()
    single = client.get(f"/refunds?dataset={one}").json
    first = client.get(f"/refunds?dataset={many}").json
    second = client.get(f'/refunds?dataset={many}&cursor={first["next_cursor"]}').json
    assert first["next_cursor"] is not None
    assert single["next_cursor"] is second["next_cursor"] is None
    assert single["items"] == first["items"] + second["items"]


@pytest.mark.parametrize("task", ["daily-breakdown", "partial-refund", "missing-refunds"])
def test_render_escapes_values_and_formats_cents(task):
    report = module_at(BENCHMARK / task / "environment/repo/report_app/report.py")
    html = report.render_report("<March>", [{"id": '<A"', "date": "2026-03-01",
                                            "amount_cents": 105, "net_cents": 105}])
    assert "&lt;March&gt;" in html
    assert 'data-order-id="&lt;A&quot;"' in html
    assert report.money(105) == "1.05"
    assert report.money(-105) == "-1.05"
