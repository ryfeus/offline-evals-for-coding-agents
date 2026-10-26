import pytest
import requests

from report_app.client import fetch_refunds


@pytest.mark.parametrize("pages", [
    [{"items": [], "next_cursor": None}],
    [{"items": [{"id": "R1"}], "next_cursor": None}],
    [
        {"items": [{"id": "R1"}], "next_cursor": "opaque-first"},
        {"items": [], "next_cursor": "opaque-second"},
        {"items": [{"id": "R2"}, {"id": "R3"}], "next_cursor": None},
    ],
])
def test_fetch_all_refund_pages(monkeypatch, pages):
    monkeypatch.setenv("REFUNDS_URL", "http://test-refunds:8000")
    monkeypatch.setenv("REPORT_DATASET", "test-dataset")
    calls = []

    def get(url, params, timeout):
        page = pages[len(calls)]
        calls.append((url, dict(params), timeout))
        response = requests.Response()
        response.status_code = 200
        monkeypatch.setattr(response, "json", lambda: page)
        return response

    monkeypatch.setattr("report_app.client.requests.get", get)
    assert fetch_refunds() == [item for page in pages for item in page["items"]]
    assert calls == [
        (
            "http://test-refunds:8000/refunds",
            {"dataset": "test-dataset", **(
                {"cursor": pages[index - 1]["next_cursor"]} if index else {}
            )},
            5,
        )
        for index in range(len(pages))
    ]


def test_later_page_http_error_is_not_a_partial_success(monkeypatch):
    calls = []

    def get(url, params, timeout):
        calls.append(dict(params))
        response = requests.Response()
        response.status_code = 200 if len(calls) == 1 else 503
        monkeypatch.setattr(
            response, "json",
            lambda: {"items": [{"id": "R1"}], "next_cursor": "next"},
        )
        return response

    monkeypatch.setattr("report_app.client.requests.get", get)
    with pytest.raises(requests.HTTPError):
        fetch_refunds()
    assert len(calls) == 2
