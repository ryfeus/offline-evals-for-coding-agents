"""The same deterministic gate runs locally and in CI; no credentials required."""
import hashlib
import json
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BENCHMARK = ROOT / "benchmark"
TASKS = ("daily-breakdown", "partial-refund", "missing-refunds")
HARBOR = ["uvx", "harbor==0.24.0"]


def source_hash():
    digest = hashlib.sha256()
    for path in sorted(BENCHMARK.rglob("*")):
        if path.is_file() and not {"__pycache__", ".pytest_cache", ".ruff_cache"} & set(path.parts):
            digest.update(str(path.relative_to(BENCHMARK)).encode())
            digest.update(path.read_bytes())
    return digest.hexdigest()


def run(command):
    subprocess.run(command, cwd=ROOT, check=True)


def results(job):
    return [(path.parent, json.loads(path.read_text()))
            for path in (ROOT / "runs" / job).glob("*/result.json")]


def assert_rewards(job, reward, count=3):
    trials = results(job)
    assert len(trials) == count, (job, len(trials))
    for path, trial in trials:
        assert trial.get("exception_info") is None, (path, trial.get("exception_info"))
        assert trial["verifier_result"]["rewards"]["reward"] == reward, path
        artifacts = json.loads((path / "artifacts/manifest.json").read_text())
        assert not any(item["status"] == "failed" for item in artifacts), (path, artifacts)
    return trials


def main():
    run(["uv", "run", "ruff", "check", "--config", "pyproject.toml", ".", str(BENCHMARK)])
    run(["uv", "run", "pytest", "tests", "-q"])
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    jobs = {}
    for agent, reward in (("oracle", 1), ("nop", 0)):
        job = f"gate-{stamp}-{agent}"
        run(HARBOR + ["run", "-p", str(BENCHMARK), "-a", agent, "-e", "docker",
                      "-n", "1", "-k", "1", "-r", "0", "-o", str(ROOT / "runs"),
                      "--job-name", job])
        trials = assert_rewards(job, reward)
        assert {trial["task_name"] for _, trial in trials} == set(TASKS)
        assert all(trial["source"] == "benchmark" for _, trial in trials)
        if agent == "nop":
            for path, trial in trials:
                primary = json.loads((path / "verifier/primary.json").read_text())
                assert any(c["name"] == "smoke" and c["actual"] for c in primary["checks"])
                criterion = "daily" if trial["task_name"] == "daily-breakdown" else "total"
                assert any(c["name"] == criterion and not c["actual"]
                           for c in primary["checks"]), primary
        jobs[agent] = job

    # A patched paginator with a constant primary total must fail alternate data.
    wrong = ROOT / ".build/controls/hardcoded-total"
    if wrong.exists():
        shutil.rmtree(wrong)
    shutil.copytree(BENCHMARK / "missing-refunds", wrong,
                    ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache", ".ruff_cache"))
    with (wrong / "solution/solve.sh").open("a") as solve:
        solve.write("\npython - <<'PYCODE'\nfrom pathlib import Path\n"
                    "p = Path('report_app/report.py')\n"
                    "p.write_text(p.read_text().replace("
                    "'total = sum(row[\\\"net_cents\\\"] for row in rows)', 'total = 10000'))\n"
                    "PYCODE\n")
    job = f"gate-{stamp}-hardcoded"
    run(HARBOR + ["run", "-p", str(wrong), "-a", "oracle", "-e", "docker", "-n", "1",
                  "-r", "0", "-o", str(ROOT / "runs"), "--job-name", job])
    trials = assert_rewards(job, 0, count=1)
    path = trials[0][0]
    assert json.loads((path / "verifier/primary.json").read_text())["functional_pass"]
    assert not json.loads((path / "verifier/three-pages.json").read_text())["functional_pass"]
    jobs["hardcoded"] = job
    (ROOT / "runs/gate.json").write_text(json.dumps(
        {"status": "passed", "source_sha256": source_hash(), "jobs": jobs}, indent=2
    ))
    print("Gate passed: oracle 3/3, nop 0/3, hardcoded control rejected.")


if __name__ == "__main__":
    try:
        main()
    except (AssertionError, subprocess.CalledProcessError) as error:
        print(f"Gate failed: {error}", file=sys.stderr)
        sys.exit(1)
