"""Run all three benchmark tasks together, one Harbor job per selected model."""
import argparse
import json
import os
import shutil
import subprocess
from datetime import datetime, timezone

from check import BENCHMARK, HARBOR, ROOT, TASKS, source_hash
from collect_run import collect
from judge_explanation import judge
from simulate import aws_credentials

MODELS = {
    "sonnet-5.5": ("claude-code", "us.anthropic.claude-sonnet-5-5"),
    "haiku-5.5": ("haiku", "us.anthropic.claude-haiku-5-5"),
    "sol-6.1": ("codex", "us.openai.gpt-6.1-sol"),
    "luna-6": ("luna", "us.openai.gpt-6-luna"),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("models", nargs="+", choices=MODELS)
    args = parser.parse_args()
    gate = json.loads((ROOT / "runs/gate.json").read_text())
    assert gate["status"] == "passed" and gate["source_sha256"] == source_hash(), "Rerun check.py"
    snapshot = ROOT / "runs/sources" / source_hash()
    if not snapshot.exists():
        shutil.copytree(BENCHMARK, snapshot / "benchmark",
                        ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache", ".ruff_cache"))
        shutil.copytree(ROOT / "configs", snapshot / "configs")

    credentials = aws_credentials()
    os.environ.update(credentials)
    for key in ("AWS_PROFILE", "OPENAI_API_KEY", "OPENAI_BASE_URL", "ANTHROPIC_API_KEY",
                "ANTHROPIC_BASE_URL", "CLAUDE_CODE_OAUTH_TOKEN", "CODEX_AUTH_JSON_PATH",
                "CODEX_FORCE_AUTH_JSON", "AWS_BEARER_TOKEN_BEDROCK"):
        os.environ.pop(key, None)

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    summary = {"source_sha256": source_hash(), "gate": gate, "jobs": []}
    summary_path = ROOT / "runs" / f"benchmark-{stamp}.json"
    for model in args.models:
        config_name, profile = MODELS[model]
        availability = json.loads(subprocess.check_output(
            ["aws", "bedrock", "get-inference-profile", "--region", "us-west-2",
             "--inference-profile-identifier", profile,
             "--query", "{id:inferenceProfileId,status:status}", "--output", "json"], text=True,
        ))
        assert availability["status"] == "ACTIVE", availability
        name = f"benchmark-{stamp}-{model}"
        # Harbor 0.24.0 ignores -m when -c already defines agents and -a is absent.
        command = HARBOR + ["run", "-c", f"configs/{config_name}.yaml",
                            "-p", str(BENCHMARK), "-o", str(ROOT / "runs"), "--job-name", name]
        resolved = json.loads(subprocess.check_output(
            command + ["--print-config"], cwd=ROOT, text=True,
        ))
        assert resolved["agents"][0]["model_name"] == profile, resolved["agents"]
        print(f"Starting {name}: all three tasks, one concurrent trial", flush=True)
        completed = subprocess.run(command, cwd=ROOT)
        job = collect(ROOT / "runs" / name)
        trials = []
        for result_path in sorted(job.glob("*/result.json")):
            result = json.loads(result_path.read_text())
            assert result["agent_info"]["model_info"]["name"] == profile, result_path
            if result["task_name"] == "missing-refunds":
                judge(result_path.parent)
            trials.append({
                "task": result["task_name"], "source": result.get("source"),
                "result": str(result_path.relative_to(ROOT)),
                "reward": (result.get("verifier_result") or {}).get("rewards"),
                "exception": result.get("exception_info"),
                "agent_result": result.get("agent_result"),
            })
        # Saved configurations retain environment references, never credential values.
        for path in job.rglob("*"):
            if path.is_file() and path.stat().st_size < 20_000_000:
                content = path.read_bytes()
                for key in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_SESSION_TOKEN"):
                    if credentials[key].encode() in content:
                        raise RuntimeError(f"Credential found in artifact: {path}; sanitize before sharing")
        summary["jobs"].append({"name": name, "model": profile, "availability": availability,
                                "exit_code": completed.returncode, "trials": trials})
        summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2))
        assert {trial["task"] for trial in trials} == set(TASKS), name
        assert all(trial["source"] == "benchmark" for trial in trials), name
        print(f"Saved {name}: {len(trials)} trials", flush=True)
        if completed.returncode or any(trial["exception"] for trial in trials):
            raise RuntimeError(f"Infrastructure/agent error in {name}; retained without retry")
    print(f"Batch summary: {summary_path}", flush=True)


if __name__ == "__main__":
    main()
