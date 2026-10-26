"""Existing fixture service plus explicit cursor pages and verifier-only log reset."""
import json
from pathlib import Path

from flask import Flask, jsonify, request

app = Flask(__name__)
datasets = json.loads(Path('/service/fixtures.json').read_text())
events = []
count = 0
log = Path('/tmp/requests.jsonl')
log.touch()


@app.get('/health')
def health():
    return jsonify(status='ok', datasets=list(datasets))


@app.route('/verifier-log', methods=['GET', 'DELETE'])
def verifier_log():
    global count
    if request.method == 'DELETE':
        events.clear()
        count = 0
        log.write_text('')
    return jsonify(count=count, events=events)


@app.get('/refunds')
def refunds():
    global count
    name = request.args.get('dataset', 'primary')
    if name not in datasets:
        return jsonify(error='unknown dataset'), 404
    dataset = datasets[name]
    cursor = request.args.get('cursor')
    if 'pages' in dataset:
        page = dataset['pages'].get(cursor or 'start')
        if page is None:
            return jsonify(error='invalid cursor'), 400
    else:
        try:
            offset = int(cursor or '0')
            if offset < 0:
                raise ValueError
        except ValueError:
            return jsonify(error='invalid cursor'), 400
        end = offset + dataset['page_size']
        page = {'items': dataset['items'][offset:end],
                'next_cursor': str(end) if end < len(dataset['items']) else None}
    count += 1
    event = {'dataset': name, 'cursor': cursor, **page}
    # A broken client can loop indefinitely; keep a bounded diagnostic prefix and exact count.
    if len(events) < 100:
        events.append(event)
        with log.open('a') as stream:
            stream.write(json.dumps(event) + '\n')
    return jsonify(page)


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8000)
