import json
import os
from pathlib import Path

from flask import Flask, jsonify, request


def create_app(fixtures, log_path=None):
    app = Flask(__name__)
    datasets = json.loads(Path(fixtures).read_text())
    if log_path:
        Path(log_path).touch()

    @app.get("/health")
    def health():
        return jsonify(status="ok", datasets=list(datasets))

    @app.get("/refunds")
    def refunds():
        name = request.args.get("dataset", "primary")
        if name not in datasets:
            return jsonify(error="unknown dataset"), 404
        dataset = datasets[name]
        try:
            offset = int(request.args.get("cursor", "0"))
            if offset < 0:
                raise ValueError
        except ValueError:
            return jsonify(error="invalid cursor"), 400
        end = offset + dataset["page_size"]
        items = dataset["items"][offset:end]
        next_cursor = str(end) if end < len(dataset["items"]) else None
        if log_path:
            with Path(log_path).open("a") as log:
                log.write(json.dumps({"dataset": name, "cursor": offset,
                                      "items": items, "next_cursor": next_cursor}) + "\n")
        return jsonify(items=items, next_cursor=next_cursor)

    return app


if __name__ == "__main__":
    create_app(os.getenv("FIXTURES", "/service/fixtures.json"), "/tmp/requests.jsonl").run(
        host="0.0.0.0", port=8000
    )
