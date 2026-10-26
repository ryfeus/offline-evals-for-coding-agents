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
    params = {"dataset": os.getenv("REPORT_DATASET", "primary")}
    while True:
        response = requests.get(
            os.getenv("REFUNDS_URL", "http://refunds:8000") + "/refunds",
            params=params, timeout=5,
        )
        response.raise_for_status()
        page = response.json()
        items.extend(page["items"])
        if page["next_cursor"] is None:
            return items
        params["cursor"] = page["next_cursor"]
