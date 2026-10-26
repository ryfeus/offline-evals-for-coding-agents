"""Run one interactive dataset job per model, retaining every attempt."""
import argparse
import hashlib
import json
import os
import subprocess
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

from check import BENCHMARK, HARBOR, ROOT, TASKS, source_hash
from collect_run import collect
from judge_explanation import judge
from run_benchmark import MODELS
from simulate import aws_credentials


def build_request(model, stamp, task=None):
    config_name, profile = MODELS[model]
    config = ROOT / "configs/interactive" / f"{config_name}.yaml"
    name = f"interactive-{stamp}-{model}" + (f"-{task}" if task else "")
    command = HARBOR + ["run", "-c", str(config), "-p", str(BENCHMARK),
                        "-o", str(ROOT / "runs"), "--job-name", name]
    if task:
        command += ["-i", task]
    return {"name": name, "tasks": [task] if task else list(TASKS), "model": profile,
            "user_model": "us.anthropic.claude-sonnet-5-5",
            "config_yaml": config.read_text(), "command": command}


def collect_trials(job, expected_tasks, *, skip_judge=False):
    job = collect(job)
    results = [(path, json.loads(path.read_text())) for path in sorted(job.glob("*/result.json"))]
    actual = [result.get("task_name") for _, result in results]
    if len(actual) != len(expected_tasks) or set(actual) != set(expected_tasks):
        raise RuntimeError(f"Expected tasks {expected_tasks}, got {actual}: {job}")
    trials = []
    for path, result in results:
        if result.get("source") != "benchmark":
            raise RuntimeError(f"Unexpected dataset source in {path}: {result.get('source')}")
        if (not skip_judge and result["task_name"] == "missing-refunds"
                and not result.get("exception_info")):
            judge(path.parent)
        dialogue = path.parent / "dialogue.md"
        trials.append({"task": result["task_name"], "result": str(path.relative_to(ROOT)),
                       "reward": result.get("verifier_result"),
                       "exception": result.get("exception_info"),
                       "dialogue": str(dialogue.relative_to(ROOT))
                       if dialogue.exists() else None})
    return trials


def job_succeeded(job):
    return (not job.get("error") and job["exit_code"] == 0
            and len(job["trials"]) == len(job["tasks"])
            and all(not trial["exception"] and trial["reward"] is not None
                    for trial in job["trials"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("models", nargs="+", choices=MODELS)
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--task", choices=TASKS, help="Run only this task; default: full dataset")
    parser.add_argument("--skip-judge", action="store_true",
                        help="Skip the additional explanation judge; synthetic user remains Sonnet")
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    gate = json.loads((ROOT / "runs/gate.json").read_text())
    assert gate["status"] == "passed" and gate["source_sha256"] == source_hash(), "Rerun check.py"
    credentials = aws_credentials()
    os.environ.update(credentials)
    for key in ("AWS_PROFILE", "OPENAI_API_KEY", "OPENAI_BASE_URL", "ANTHROPIC_API_KEY",
                "ANTHROPIC_BASE_URL", "CLAUDE_CODE_OAUTH_TOKEN", "CODEX_AUTH_JSON_PATH",
                "CODEX_FORCE_AUTH_JSON", "AWS_BEARER_TOKEN_BEDROCK"):
        os.environ.pop(key, None)

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    requests = [build_request(model, stamp, args.task) for model in dict.fromkeys(args.models)]
    for request in requests:
        resolved = json.loads(subprocess.check_output(
            request["command"] + ["--print-config"], cwd=ROOT, text=True,
        ))
        assert resolved["agents"][0]["model_name"] == request["model"]
        assert resolved["user_agent"]["model_name"] == request["user_model"]
        assert resolved["user_agent"]["user_persona_path"] == "benchmark/persona.md"
    profiles = {request[role] for request in requests for role in ("model", "user_model")}
    if not args.skip_judge and (args.task is None or args.task == "missing-refunds"):
        profiles.add("us.anthropic.claude-sonnet-5-5")
    availability = []
    for profile in sorted(profiles):
        status = json.loads(subprocess.check_output(
            ["aws", "bedrock", "get-inference-profile", "--region", "us-west-2",
             "--inference-profile-identifier", profile,
             "--query", "{id:inferenceProfileId,status:status}", "--output", "json"], text=True,
        ))
        assert status["status"] == "ACTIVE", status
        availability.append(status)

    summary = {"source_sha256": source_hash(), "gate": gate, "availability": availability,
               "concurrency": args.jobs, "skip_judge": args.skip_judge, "jobs": []}
    summary_path = ROOT / "runs" / f"interactive-{stamp}.json"
    log_dir = ROOT / ".build" / f"interactive-{stamp}"
    log_dir.mkdir(parents=True)
    summary["planned_jobs"] = requests
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"Starting {len(requests)} interactive jobs; concurrency={args.jobs}", flush=True)

    def run(request):
        name = request["name"]
        print(f"Starting {name}", flush=True)
        with (log_dir / f"{name}.log").open("w") as log:
            completed = subprocess.run(request["command"], cwd=ROOT, stdout=log,
                                       stderr=subprocess.STDOUT)
        job = ROOT / "runs" / name
        trials = collect_trials(job, request["tasks"], skip_judge=args.skip_judge)
        # Check literal credential values before allowing traces to be shared.
        for path in job.rglob("*"):
            if path.is_file():
                content = path.read_bytes()
                for key in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_SESSION_TOKEN"):
                    if credentials[key].encode() in content:
                        raise RuntimeError(f"Credential in artifact: {path}; sanitize before sharing")
        result = {"name": name, "model": request["model"], "tasks": request["tasks"],
                  "exit_code": completed.returncode, "trials": trials,
                  "config_sha256": hashlib.sha256(request["config_yaml"].encode()).hexdigest()}
        print(f"Finished {name}: {trials}", flush=True)
        return result

    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        pending = {pool.submit(run, request): request for request in requests}
        for future in as_completed(pending):
            request = pending[future]
            try:
                summary["jobs"].append(future.result())
            except Exception as error:
                summary["jobs"].append({"name": request["name"], "error": str(error)})
                print(f"Failed {request['name']}: {error}", flush=True)
            summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"Batch summary: {summary_path}", flush=True)
    assert all(job_succeeded(job) for job in summary["jobs"]), summary_path


if __name__ == "__main__":
    main()
