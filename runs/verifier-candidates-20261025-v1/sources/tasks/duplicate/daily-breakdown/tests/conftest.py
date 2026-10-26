"""Unexpected evaluator errors must not be reported as an agent's reward zero."""
import json

import pytest

from report_helpers import LOG


def pytest_runtest_makereport(item, call):
    if call.excinfo and not call.excinfo.errisinstance(
        (AssertionError, pytest.skip.Exception, pytest.xfail.Exception)
    ):
        LOG.mkdir(parents=True, exist_ok=True)
        (LOG / "error.json").write_text(json.dumps({
            "status": "verifier_error", "test": item.nodeid, "detail": str(call.excinfo.value),
        }))


def pytest_sessionfinish(session, exitstatus):
    if (LOG / "error.json").exists():
        session.exitstatus = pytest.ExitCode.INTERNAL_ERROR
