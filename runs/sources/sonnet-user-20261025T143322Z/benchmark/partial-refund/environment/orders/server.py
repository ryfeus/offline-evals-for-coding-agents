import json
import os
import sqlite3
from pathlib import Path

from flask import Flask, jsonify, request


def create_app(fixtures, database):
    app = Flask(__name__)
    datasets = json.loads(Path(fixtures).read_text())
    with sqlite3.connect(database) as connection:
        connection.execute("DROP TABLE IF EXISTS orders")
        connection.execute(
            "CREATE TABLE orders (dataset TEXT, id TEXT, date TEXT, status TEXT, amount_cents INT)"
        )
        for name, orders in datasets.items():
            connection.executemany(
                "INSERT INTO orders VALUES (?, ?, ?, ?, ?)",
                [(name, o["id"], o["date"], o["status"], o["amount_cents"]) for o in orders],
            )

    @app.get("/health")
    def health():
        return jsonify(status="ok", datasets=list(datasets))

    @app.get("/orders")
    def orders():
        dataset = request.args.get("dataset", "primary")
        if dataset not in datasets:
            return jsonify(error="unknown dataset"), 404
        month = request.args.get("month", "2026-03")
        with sqlite3.connect(database) as connection:
            connection.row_factory = sqlite3.Row
            rows = connection.execute(
                "SELECT id, date, status, amount_cents FROM orders "
                "WHERE dataset = ? AND substr(date, 1, 7) = ? ORDER BY date, id",
                (dataset, month),
            ).fetchall()
        return jsonify(items=[dict(row) for row in rows])

    return app


if __name__ == "__main__":
    create_app(os.getenv("FIXTURES", "/service/fixtures.json"), "/tmp/orders.sqlite").run(
        host="0.0.0.0", port=8000
    )
