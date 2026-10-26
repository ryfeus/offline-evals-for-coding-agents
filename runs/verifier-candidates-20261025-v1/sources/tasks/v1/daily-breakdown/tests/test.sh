#!/bin/bash
set -eu
cd /app
mkdir -p /logs/verifier
# A dead dependency is an infrastructure error, not an incorrect business result.
python /tests/preflight.py
set +e
python -m pytest /tests -q --junitxml=/logs/verifier/junit.xml
result=$?
# Check again so an API outage during a test is not a business failure.
set -e
python /tests/preflight.py
if [ "$result" -eq 0 ]; then
  echo 1 > /logs/verifier/reward.txt
elif [ "$result" -eq 1 ]; then
  echo 0 > /logs/verifier/reward.txt
else
  if [ ! -f /logs/verifier/error.json ]; then
    echo '{"status":"verifier_error"}' > /logs/verifier/error.json
  fi
  exit "$result"
fi
