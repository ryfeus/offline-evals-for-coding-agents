"""Prepare the selected Harbor view, import the same trials, and verify saved solutions."""
import argparse
from collections import defaultdict
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import subprocess
from uuid import NAMESPACE_URL, uuid5

from check import ROOT, HARBOR


def load_manifest():
    return json.loads((ROOT / "demo-manifest.json").read_text())


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def reviews_for(row, manifest):
    path = ROOT / manifest["review_dir"] / "index.json"
    index = json.loads(path.read_text()) if path.exists() else {}
    return {"task_check": index.get("checks", {}).get(row["task_version"], {"status": "pending"}),
            "analyze": index.get("analyses", {}).get(row["key"], {"status": "pending"})}


def prepare():
    # Use the pinned Harbor runtime for its native result/statistics types.
    from harbor.models.job.result import JobResult, JobStats
    from harbor.models.trial.result import TrialResult
    from harbor.publisher.packager import Packager

    manifest = load_manifest()
    for key, task in manifest["task_versions"].items():
        actual = "sha256:" + Packager.compute_content_hash(ROOT / task["path"])[0]
        if actual != task["lock_digest"]:
            raise ValueError(f"Task snapshot changed: {key}")
    view = ROOT / manifest["viewer_dir"]
    marker = view / ".demo-view"
    if view.exists():
        if not marker.exists() or view.is_symlink():
            raise ValueError(f"Refusing to replace unmanaged directory: {view}")
        shutil.rmtree(view)
    view.mkdir(parents=True)
    marker.write_text("Generated from demo-manifest.json; originals stay in runs/.\n")
    jobs = defaultdict(list)
    for row in manifest["trials"]:
        jobs[row["viewer_job"]].append(row)
    for job, rows in jobs.items():
        folder = view / job
        results = []
        agents = {}
        analyses = []
        for row in rows:
            source = ROOT / row["path"]
            target = folder / source.name
            shutil.copytree(source, target)
            result = TrialResult.model_validate_json((target / "result.json").read_text())
            if result.id.hex != row["trial_id"].replace("-", ""):
                raise ValueError(f"Trial identity changed: {row['key']}")
            if result.verifier_result.rewards["reward"] != row["functional_reward"]:
                raise ValueError(f"Historical reward changed: {row['key']}")
            agents[result.config.agent.name] = result.config.agent.model_dump(mode="json")
            context = {**row, "reviews": reviews_for(row, manifest),
                       "note": "Selected-view copy. Trial result is unchanged; job totals "
                               "are derived only from selected trials."}
            if row.get("source_path"):
                parent = next((r for r in manifest["trials"]
                               if r["path"] == row["source_path"]), None)
                if parent:
                    context["source_viewer_url"] = (
                        f"http://127.0.0.1:8081/jobs/{parent['viewer_job']}/trials/"
                        f"{Path(parent['path']).name}")
            save(target / "artifacts/demo-context.json", context)
            note = [f"# Demo: {row['key']}", "", f"Type: **{row['kind']}**. {row['purpose']}",
                    f"Functional reward: **{row['functional_reward']}**.",
                    f"Task snapshot: `{row['task_version']}`.", "",
                    "Native review validity is separate from criteria outcomes and functional reward."]
            if result.config.source_trial:
                note += ["", "**Verifier-only regrade: no new coding agent or synthetic user ran.**",
                         "Native trial rows retain source usage from historical result.json; "
                         "those costs are not new regrade spend. Demo job totals exclude them.",
                         f"Source: `{row.get('source_path', '')}`."]
                if context.get("source_viewer_url"):
                    note.append(f"[Open source trial]({context['source_viewer_url']})")
            elif result.config.user_agent:
                note += ["", "Native Cost USD is synthetic-user usage, not total cost.",
                         "Trajectory → Conversation shows the coding agent; "
                         "User-agent trajectory shows the synthetic user."]
            note += ["", "Review reports: task_check.json, analyze.json; "
                     "trial analysis is also available in the Analysis tab."]
            (target / "artifacts/00-demo.md").write_text("\n".join(note) + "\n")
            for kind, report in context["reviews"].items():
                if report.get("report"):
                    shutil.copy2(ROOT / report["report"], target / "artifacts" / f"{kind}.json")
            analysis = context["reviews"]["analyze"]
            if analysis.get("report"):
                analyses.extend(json.loads((ROOT / analysis["report"]).read_text())["results"])
            # Aggregate headers must not count inherited model usage as new regrade usage.
            aggregate = result.model_copy(deep=True)
            if result.config.source_trial:
                aggregate.agent_result = None
            results.append(aggregate)
        if analyses:
            # Native report rows are copied verbatim into a selected-job aggregate.
            save(folder / "analysis.json", {"results": analyses})
        stats = JobStats.from_trial_results(results, n_total_trials=len(results))
        for evaluation in stats.evals.values():
            rewards = evaluation.reward_stats.get("reward", {})
            count = sum(len(names) for names in rewards.values())
            if count:
                evaluation.metrics = [{"mean": sum(float(v) * len(names)
                                                   for v, names in rewards.items()) / count}]
        summary = JobResult(
            id=uuid5(NAMESPACE_URL, "demo:" + job + ":" + ",".join(r["trial_id"] for r in rows)),
            started_at=min(r.started_at for r in results),
            finished_at=max(r.finished_at for r in results),
            n_total_trials=len(results), stats=stats,
        )
        (folder / "result.json").write_text(summary.model_dump_json(indent=2))
        save(folder / "config.json", {
            "job_name": job, "jobs_dir": str(view.relative_to(ROOT)),
            "n_attempts": 1, "n_concurrent_trials": 1, "retry": {"max_retries": 0},
            "environment": {"type": "docker"}, "agents": list(agents.values()),
            "tasks": [{"path": manifest["task_versions"][r["task_version"]]["path"]}
                      for r in rows],
        })
        (folder / "job.log").write_text("Read-only demo projection; no agents executed here.\n")
    print(f"Harbor view: {len(manifest['trials'])} trials in {len(jobs)} jobs: {view}")


def import_runs():
    from mlflow import MlflowClient
    from track_mlflow import log_trials

    manifest = load_manifest()
    storage = ROOT / manifest["mlflow_dir"]
    storage.mkdir(parents=True, exist_ok=True)
    uri = f"sqlite:///{storage / 'mlflow.db'}"
    client = MlflowClient(tracking_uri=uri)
    experiment = client.get_experiment_by_name(manifest["experiment"])
    if experiment:
        existing = client.search_runs([experiment.experiment_id], max_results=1000)
        allowed = {r["trial_id"] for r in manifest["trials"]}
        if any(r.data.tags.get("harbor.trial_id") not in allowed for r in existing):
            raise ValueError("Demo store contains foreign runs; use a new mlflow_dir, do not delete history")
    mapping = {}
    # Sources precede regrades in the manifest; preserved trial IDs link the runs.
    for row in manifest["trials"]:
        run_id, = log_trials(ROOT / row["path"], tracking_uri=uri,
                            experiment=manifest["experiment"], demo_entry=row,
                            demo_reviews=reviews_for(row, manifest))
        run = client.get_run(run_id)
        mapping[row["key"]] = {"run_id": run_id, "trace_id": run.data.tags["harbor.trace_id"],
                               "url": f"http://127.0.0.1:5002/#/experiments/{run.info.experiment_id}/runs/{run_id}"}
    save(ROOT / ".build/demo/mlflow-links.json", mapping)
    print(f"Imported {len(mapping)} selected trials into {uri}")


def regrade():
    manifest = load_manifest()
    env = dict(os.environ)
    for key in list(env):
        if key.startswith(("AWS_", "OPENAI_", "ANTHROPIC_", "CLAUDE_CODE_OAUTH")):
            env.pop(key)
    env.update(AWS_CONFIG_FILE="/dev/null", AWS_SHARED_CREDENTIALS_FILE="/dev/null",
               AWS_EC2_METADATA_DISABLED="true")
    output = ROOT / ".build/demo/verifier-validation" / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    output.mkdir(parents=True)
    checks = [("duplicate-original", "duplicate-v2", 0),
              ("duplicate-repair", "duplicate-v2", 1),
              ("duplicate-repair", "daily-v1", 1)]
    results = []
    for key, version, expected in checks:
        row = next(r for r in manifest["trials"] if r["key"] == key)
        name = key + "-" + version
        command = HARBOR + ["trial", "regrade", row["path"], "-p",
                            manifest["task_versions"][version]["path"], "-e", "docker",
                            "-o", str(output.relative_to(ROOT)), "--trial-name", name]
        result = subprocess.run(command, cwd=ROOT, env=env)
        data = json.loads((output / name / "result.json").read_text())
        actual = (data.get("verifier_result") or {}).get("rewards", {}).get("reward")
        results.append({"source": key, "version": version, "command": command,
                        "exit_code": result.returncode, "reward": actual, "expected": expected,
                        "exception": data.get("exception_info")})
        save(output / "validation.json", results)
        if result.returncode or data.get("exception_info") or actual != expected:
            raise RuntimeError(f"Regrade failed: {name}; retained at {output}")
    print(f"Verifier-only validation: FAIL / PASS / PASS; {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["prepare", "import", "regrade"])
    args = parser.parse_args()
    {"prepare": prepare, "import": import_runs, "regrade": regrade}[args.command]()
