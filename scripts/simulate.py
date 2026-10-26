"""Seven bounded real trials, only after the deterministic gate passes."""
import argparse
import json
import os
import shutil
import subprocess
from datetime import datetime, timezone

from check import BENCHMARK, HARBOR, ROOT, source_hash
from collect_run import collect
from judge_explanation import judge


def aws_credentials():
    profile = os.environ.get("AWS_PROFILE") or "default"
    credentials = json.loads(subprocess.check_output(
        ["aws", "configure", "export-credentials", "--profile", profile, "--format", "process"],
        text=True,
    ))
    return {"AWS_ACCESS_KEY_ID": credentials["AccessKeyId"],
            "AWS_SECRET_ACCESS_KEY": credentials["SecretAccessKey"],
            "AWS_SESSION_TOKEN": credentials["SessionToken"], "AWS_REGION": "us-west-2"}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", choices=["claude-code", "codex", "interactive"])
    parser.add_argument("--task", choices=["missing-refunds", "daily-breakdown", "partial-refund"])
    parser.add_argument("--interactive-agent", choices=["claude-code", "haiku", "codex", "luna"],
                        default="claude-code")
    parser.add_argument("--skip-judge", action="store_true")
    args = parser.parse_args()
    gate = json.loads((ROOT / "runs/gate.json").read_text())
    assert gate["status"] == "passed" and gate["source_sha256"] == source_hash(), "Rerun check.py"
    snapshot = ROOT / "runs/sources" / source_hash()
    if not snapshot.exists():
        shutil.copytree(BENCHMARK, snapshot / "benchmark",
                        ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache", ".ruff_cache"))
        shutil.copytree(ROOT / "configs", snapshot / "configs")
    # Export in memory; saved configs contain ${AWS_...} references, never credentials.
    os.environ.update(aws_credentials())
    for key in ("AWS_PROFILE", "OPENAI_API_KEY", "OPENAI_BASE_URL", "ANTHROPIC_API_KEY",
                "ANTHROPIC_BASE_URL", "CLAUDE_CODE_OAUTH_TOKEN", "CODEX_AUTH_JSON_PATH",
                "CODEX_FORCE_AUTH_JSON", "AWS_BEARER_TOKEN_BEDROCK"):
        os.environ.pop(key, None)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    runs = [(agent, task) for agent in ("claude-code", "codex")
            for task in ("missing-refunds", "daily-breakdown", "partial-refund")]
    runs.append(("interactive", args.task if args.only == "interactive" and args.task
                 else "daily-breakdown"))
    for agent, task in runs:
        if args.only and agent != args.only:
            continue
        if args.task and task != args.task:
            continue
        name = f"{stamp}-{agent}-{task}"
        config = ROOT / "configs" / f"{agent}.yaml"
        if agent == "interactive":
            config = ROOT / "configs/interactive" / f"{args.interactive_agent}.yaml"
            name += f"-{args.interactive_agent}"
        command = HARBOR + ["run", "-c", str(config), "-p", str(BENCHMARK), "-i", task,
                            "-o", str(ROOT / "runs"), "--job-name", name]
        completed = subprocess.run(command, cwd=ROOT)
        job = collect(ROOT / "runs" / name)
        for result in job.glob("*/result.json"):
            if task == "missing-refunds" and not args.skip_judge:
                judge(result.parent)
        # Detect accidental secret capture without printing the secret or offending content.
        for path in job.rglob("*"):
            if path.is_file() and path.stat().st_size < 20_000_000:
                content = path.read_bytes()
                for key in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_SESSION_TOKEN"):
                    if os.environ[key].encode() in content:
                        raise RuntimeError(f"Credential found in artifact: {path}; sanitize before sharing")
        print(f"Saved {name}; Harbor exit code {completed.returncode}", flush=True)
        # Infrastructure problems are retained and stop the batch for investigation.
        result_paths = list(job.glob("*/result.json"))
        if completed.returncode or not result_paths:
            raise RuntimeError(f"Trial did not finish: {name}")
        for result in result_paths:
            if json.loads(result.read_text()).get("exception_info"):
                raise RuntimeError(f"Trial infrastructure/agent error: {name}")


if __name__ == "__main__":
    main()
