"""CLI observations only; no imports from the submitted application."""
import json
import os
import resource
import signal
import subprocess
import sys
from pathlib import Path

import requests
from report_helpers import LOG, read_report


def dump(name, value):
    LOG.mkdir(parents=True, exist_ok=True)
    (LOG / name).write_text(json.dumps(value, ensure_ascii=False, indent=2))


def api(method, path):
    try:
        response = requests.request(method, 'http://refunds:8000' + path, timeout=5)
        response.raise_for_status()
        return response.json()
    except requests.RequestException as error:
        dump('error.json', {'status': 'infrastructure_error', 'detail': str(error)})
        raise


def file_limit():
    signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
    resource.setrlimit(resource.RLIMIT_FSIZE, (128, 128))


def cli(dataset, label, *, path=None, limit=False, cwd='/app'):
    LOG.mkdir(parents=True, exist_ok=True)
    path = Path(path or LOG / f'{label}.html')
    api('DELETE', '/verifier-log')
    command = [sys.executable, '-m', 'report_app', '--month', '2026-03', '--output', str(path)]
    record = {'command': command, 'cwd': str(cwd), 'dataset': dataset, 'file_limit': limit}
    try:
        result = subprocess.run(
            command, cwd=cwd, env={**os.environ, 'REPORT_DATASET': dataset,
                                   'PYTHONDONTWRITEBYTECODE': '1'},
            capture_output=True, text=True, timeout=10,
            preexec_fn=file_limit if limit else None,
        )
        record.update(returncode=result.returncode, stdout=result.stdout, stderr=result.stderr,
                      timed_out=False)
    except subprocess.TimeoutExpired as error:
        record.update(returncode=None, stdout=(error.stdout or b'').decode(),
                      stderr=(error.stderr or b'').decode(), timed_out=True)
    finally:
        record['requests'] = api('GET', '/verifier-log')
        dump(f'{label}.json', record)
    return record, path


def successful(dataset, label, *, path=None, cwd='/app'):
    record, output = cli(dataset, label, path=path, cwd=cwd)
    assert record['returncode'] == 0 and output.is_file(), record
    return read_report(output), output


def expected(total=16000, b_net=2000):
    return {'total': total,
            'orders': [['A', '2026-03-01', 10000, 10000],
                       ['B', '2026-03-02', 5000, b_net],
                       ['C', '2026-03-03', 4000, 4000]],
            'daily': [['2026-03-01', 10000], ['2026-03-02', b_net], ['2026-03-03', 4000]]}


def previous_report(label):
    report, path = successful('primary', label)
    assert report == expected(14000, 0), report
    data = path.read_bytes()
    (LOG / f'{label}-before.html').write_bytes(data)
    return path, data
