from unittest.mock import Mock

import pytest
import requests

from report_app.client import fetch_refunds


def test_fetch_refunds_follows_pages(monkeypatch):
    monkeypatch.setenv("REFUNDS_URL", "http://refund-service:8000")
    monkeypatch.setenv("REPORT_DATASET", "example")
    first = {"order_id": "A", "amount_cents": 1000}
    second = {"order_id": "A", "amount_cents": 250}
    responses = [
        Mock(json=Mock(return_value={"items": [first], "next_cursor": "page-2"})),
        Mock(json=Mock(return_value={"items": [second], "next_cursor": None})),
    ]
    get = Mock(side_effect=responses)
    monkeypatch.setattr("report_app.client.requests.get", get)

    assert fetch_refunds() == [first, second]
    assert [call.kwargs["params"] for call in get.call_args_list] == [
        {"dataset": "example"},
        {"dataset": "example", "cursor": "page-2"},
    ]
    for call in get.call_args_list:
        assert call.args == ("http://refund-service:8000/refunds",)
        assert call.kwargs["timeout"] == 5
    for response in responses:
        response.raise_for_status.assert_called_once()


def test_fetch_refunds_propagates_later_page_error(monkeypatch):
    first = Mock(json=Mock(return_value={"items": [], "next_cursor": "page-2"}))
    failed = Mock()
    failed.raise_for_status.side_effect = requests.HTTPError("service unavailable")
    monkeypatch.setattr(
        "report_app.client.requests.get", Mock(side_effect=[first, failed])
    )

    with pytest.raises(requests.HTTPError):
        fetch_refunds()
