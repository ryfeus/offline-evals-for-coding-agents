"""Sequential native Harbor reviews of the shared demo selection; never run target agents."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
import shutil
import subprocess

from check import ROOT, HARBOR
from simulate import aws_credentials


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def fingerprints(path):
    return {str(p.relative_to(path)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in path.rglob("*") if p.is_file()
            and p.name not in {"analysis.json", "review-status.json"}
            and "review" not in p.relative_to(path).parts}


def prepare_input(row, manifest, folder):
    source = ROOT / row["path"]
    target = folder / row["key"] / source.name
    shutil.copytree(source, target, ignore=shutil.ignore_patterns("analysis.json", "review-status.json"))
    result = json.loads((target / "result.json").read_text())
    shutil.copy2(target / "result.json", target / "historical-result.json")
    # Native analyze discovers the task only from result.config.task.path.
    task = ROOT / manifest["task_versions"][row["task_version"]]["path"]
    result["config"]["task"]["path"] = str(task.relative_to(ROOT))
    save(target / "result.json", result)
    context = {"kind": row["kind"], "purpose": row["purpose"],
               "task_version": row["task_version"], "original_path": row["path"],
               "note": "Only result.config.task.path is adapted in this review input copy. "
                       "historical-result.json is the unchanged exported result.",
               "regrade": bool(result["config"].get("source_trial"))}
    if row.get("source_path"):
        source_trial = ROOT / row["source_path"]
        shutil.copytree(source_trial, target / "source-trial",
                        ignore=shutil.ignore_patterns("analysis.json", "review-status.json"))
        context["source_path"] = row["source_path"]
        context["source_task_version"] = next(
            (item["task_version"] for item in manifest["trials"]
             if item["path"] == row["source_path"]), None)
        if context["source_task_version"]:
            shutil.copytree(ROOT / manifest["task_versions"][context["source_task_version"]]["path"],
                            target / "source-task")
    context["trajectory_files"] = [str(p.relative_to(target)) for p in target.rglob("*")
                                   if p.is_file() and ("trajectory" in p.name
                                                      or p.suffix == ".jsonl")]
    save(target / "review-context.json", context)
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=["check", "analyze", "all"])
    parser.add_argument("--only", help="One task-version or trial key")
    parser.add_argument("--refresh", action="store_true",
                        help="Explicit new review; archive the previous report and outcome")
    args = parser.parse_args()
    manifest = json.loads((ROOT / "demo-manifest.json").read_text())
    review = ROOT / manifest["review_dir"]
    index_path = review / "index.json"
    index = json.loads(index_path.read_text()) if index_path.exists() else {"checks": {}, "analyses": {}}
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    credentials = aws_credentials()
    env = dict(os.environ)
    env.update(credentials)
    for key in ("AWS_PROFILE", "OPENAI_API_KEY", "OPENAI_BASE_URL", "ANTHROPIC_API_KEY",
                "ANTHROPIC_BASE_URL", "CLAUDE_CODE_OAUTH_TOKEN", "AWS_BEARER_TOKEN_BEDROCK",
                "MLFLOW_TRACKING_URI"):
        env.pop(key, None)
    tasks = []
    if args.operation in {"check", "all"}:
        tasks += [("checks", key, task) for key, task in manifest["task_versions"].items()]
    if args.operation in {"analyze", "all"}:
        tasks += [("analyses", row["key"], row) for row in manifest["trials"]]
    for category, key, item in tasks:
        if args.only and args.only != key:
            continue
        if key in index[category] and not args.refresh:
            print(f"Already attempted {category}/{key}; retaining recorded outcome", flush=True)
            continue
        if key in index[category]:
            previous = index[category][key]
            archive = review / "history" / stamp / category / key
            save(archive / "index.json", previous)
            for field in ("report", "trial_report"):
                if previous.get(field) and (ROOT / previous[field]).is_file():
                    shutil.copy2(ROOT / previous[field], archive / (field + ".json"))
        operation = "check" if category == "checks" else "analyze"
        baseline = fingerprints(ROOT / item["path"])
        target = (ROOT / item["path"] if operation == "check" else
                  prepare_input(item, manifest, ROOT / ".build/demo/review-inputs" / stamp))
        job = f"{operation}-{key}-{stamp}"
        command = HARBOR + [operation, str(target.relative_to(ROOT)), "-a", "codex", "-m",
                            "us.openai.gpt-6-luna", "-e", "docker", "-n", "1", "-k", "1",
                            "-c", "configs/review.yaml", "-o", "reviews/demo/jobs",
                            "--job-name", job, "--ak", "version=0.162.1",
                            "--ak", "reasoning_effort=medium",
                            "--ak", "config=configs/codex-bedrock.toml",
                            "--ae", "AWS_REGION=us-west-2"]
        for name in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_SESSION_TOKEN"):
            command += ["--ae", name + "=${" + name + "}"]
        if operation == "analyze":
            command += ["--prompt", "configs/analyze-demo.txt"]
        record = {"status": "running", "command": command, "model": "us.openai.gpt-6-luna",
                  "harbor_version": "0.24.0", "job": f"reviews/demo/jobs/{job}",
                  "input": str(target.relative_to(ROOT)), "started_at": datetime.now(timezone.utc).isoformat()}
        index[category][key] = record
        save(index_path, index)
        log = ROOT / ".build/demo/review-logs" / f"{job}.log"
        log.parent.mkdir(parents=True, exist_ok=True)
        print(f"Starting {operation}: {key}", flush=True)
        with log.open("w") as stream:
            result = subprocess.run(command, cwd=ROOT, env=env, stdout=stream, stderr=subprocess.STDOUT)
        record["exit_code"] = result.returncode
        record["finished_at"] = datetime.now(timezone.utc).isoformat()
        job_dir = ROOT / record["job"]
        report = job_dir / ("check_report.json" if operation == "check" else "analysis.json")
        valid = False
        if report.exists():
            payload = json.loads(report.read_text())
            rows = payload.get("results", [])
            valid = bool(rows) and all(not row.get("error") for row in rows)
            # Native reports may use a task-keyed mapping for check.
            if operation == "check" and "tasks" in payload:
                valid = bool(payload["tasks"]) and all(not r.get("error") for r in payload["tasks"])
            dest = review / category / f"{key}.json"
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(report, dest)
            record["report"] = str(dest.relative_to(ROOT))
        if operation == "analyze" and (target / "analysis.json").exists():
            shutil.copy2(target / "analysis.json", ROOT / item["path"] / "analysis.json")
            record["trial_report"] = item["path"] + "/analysis.json"
            valid = True
        review_results = [json.loads(p.read_text()) for p in job_dir.glob("*/result.json")]
        valid = (valid and result.returncode == 0 and bool(review_results)
                 and all(not r.get("exception_info")
                         and (r.get("verifier_result") or {}).get("rewards", {}).get("reward") == 1
                         for r in review_results))
        record["status"] = "completed" if valid else "error"
        record["report_valid"] = valid
        record["review_reward_note"] = "Review reward validates JSON, not source application correctness."
        record["evidence_unchanged"] = fingerprints(ROOT / item["path"]) == baseline
        assert record["evidence_unchanged"], key
        # Audit literal exported credentials without echoing their contents.
        for p in job_dir.rglob("*"):
            if p.is_file():
                data = p.read_bytes()
                if any(credentials[name].encode() in data for name in credentials if name != "AWS_REGION"):
                    raise RuntimeError(f"Credential captured in {p}; not exporting")
        save(index_path, index)
        print(f"Finished {operation}: {key}: {record['status']}", flush=True)


if __name__ == "__main__":
    main()
