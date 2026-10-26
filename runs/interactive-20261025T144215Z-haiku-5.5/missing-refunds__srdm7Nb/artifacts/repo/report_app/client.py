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
    items = []
    cursor = None
    while True:
        params = {"dataset": os.getenv("REPORT_DATASET", "primary")}
        if cursor is not None:
            params["cursor"] = cursor
        response = requests.get(
            os.getenv("REFUNDS_URL", "http://refunds:8000") + "/refunds",
            params=params,
            timeout=5,
        )
        response.raise_for_status()
        body = response.json()
        items.extend(body["items"])
        cursor = body["next_cursor"]
        if cursor is None:
            return items
