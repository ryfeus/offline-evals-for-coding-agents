"""Keep Harbor's raw output; add a small, human-readable manifest and patch."""
import json
import subprocess
from pathlib import Path

from check import ROOT, source_hash
from track_mlflow import log_if_enabled
from trial_metrics import save_metrics


def collect(job):
    job = Path(job)
    for result_path in job.glob("*/result.json"):
        trial = result_path.parent
        result = json.loads(result_path.read_text())
        save_metrics(trial, result)
        repo = trial / "artifacts/repo"
        if (repo / ".git").exists():
            base = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True)
            patch = subprocess.check_output(["git", "-C", str(repo), "diff", "--binary", "HEAD"])
            (trial / "changes.patch").write_bytes(patch)
            (trial / "baseline-commit.txt").write_text(base)
        trajectory = trial / "agent/trajectory.json"
        bridge = trial / "agent/bridge-trajectory.json"
        if bridge.exists():
            # ACP's exported messages have the same shape for Claude Code and Codex.
            data = json.loads(bridge.read_text())
            dialogue = []
            for event in data["session"]["state"]["messages"]:
                for key, role in (("User", "user"), ("Agent", "assistant")):
                    if key not in event:
                        continue
                    message = "\n".join(part["Text"] for part in event[key]["content"]
                                        if "Text" in part)
                    if message:
                        dialogue.append((role, message))
            (trial / "dialogue.md").write_text("\n\n".join(
                f"**{role}**\n\n{message}" for role, message in dialogue
            ))
            answers = [message for role, message in dialogue if role == "assistant"]
            if answers:
                (trial / "answer.txt").write_text(answers[-1])
        elif trajectory.exists():
            data = json.loads(trajectory.read_text())
            messages = [step.get("message", "") for step in data.get("steps", [])
                        if step.get("source") == "agent" and not step.get("tool_calls")]
            if messages:
                (trial / "answer.txt").write_text(str(messages[-1]))
        manifest = {
            "source_sha256": source_hash(), "harbor_version": "0.24.0",
            "task_checksum": result.get("task_checksum"),
            "task": result.get("task_name"), "agent": result.get("agent_info"),
            "reward": result.get("verifier_result"), "exception": result.get("exception_info"),
            "note": "Full repository includes untracked files; changes.patch covers tracked files.",
        }
        previous = trial / "manifest.json"
        if previous.exists():
            manifest["source_sha256"] = json.loads(previous.read_text())["source_sha256"]
        artifacts = trial / "artifacts/manifest.json"
        if artifacts.exists():
            manifest["artifact_errors"] = [
                item for item in json.loads(artifacts.read_text()) if item["status"] == "failed"
            ]
        (trial / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2))
    log_if_enabled(job)
    return job


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("job", type=Path)
    args = parser.parse_args()
    collect(ROOT / args.job)
