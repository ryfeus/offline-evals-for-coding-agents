"""Record actual assertion failures separately from broken tests/imports/setup."""
import json
import os
from pathlib import Path

observations = {'collected': [], 'events': []}


def pytest_collection_finish(session):
    observations['collected'] = [item.nodeid for item in session.items]


def pytest_runtest_makereport(item, call):
    if call.excinfo:
        observations['events'].append({'nodeid': item.nodeid, 'phase': call.when,
                                       'type': call.excinfo.typename,
                                       'detail': str(call.excinfo.value)})


def pytest_sessionfinish(session, exitstatus):
    observations['exitstatus'] = int(exitstatus)
    Path(os.environ['REGRESSION_AUDIT']).write_text(json.dumps(observations, indent=2))
