#!/bin/bash
set -eu
cd /app
mkdir -p /logs/verifier
# A dead dependency is an infrastructure error, not an incorrect business result.
python /tests/preflight.py
set +e
python -m pytest /tests/test_outputs.py -q --junitxml=/logs/verifier/junit.xml
result=$?
set -e
if [ "$result" -eq 0 ]; then
  echo 1 > /logs/verifier/reward.txt
elif [ "$result" -eq 1 ]; then
  echo 0 > /logs/verifier/reward.txt
else
  echo '{"status":"verifier_error"}' > /logs/verifier/error.json
  exit "$result"
fi
