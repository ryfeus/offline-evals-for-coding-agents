import os

import requests


def fetch_orders(month):
    response = requests.get(
        os.getenv("ORDERS_URL", "http://orders:8000") + "/orders",
        params={"month": month, "dataset": os.getenv("REPORT_DATASET", "primary")},
        timeout=5,
    )
    response.raise_for_status()
    return response.json()["items"]


def fetch_refunds():
    url = os.getenv("REFUNDS_URL", "http://refunds:8000") + "/refunds"
    params = {"dataset": os.getenv("REPORT_DATASET", "primary")}
    refunds = []
    seen_cursors = set()

    while True:
        response = requests.get(url, params=params, timeout=5)
        response.raise_for_status()
        page = response.json()
        refunds.extend(page["items"])

        cursor = page["next_cursor"]
        if cursor is None:
            return refunds
        if cursor in seen_cursors:
            raise ValueError(f"Refunds API repeated cursor: {cursor}")

        seen_cursors.add(cursor)
        params["cursor"] = cursor
