"""Record completed Harbor trials in MLflow; importing saved results makes no model calls."""
import argparse
from datetime import datetime
import hashlib
import json
import math
import os
from pathlib import Path
import sys

from check import ROOT
from harbor_traces import log_trace
from trial_metrics import collect_metrics, completed_trials, save_metrics

EXPERIMENT = "harbor-benchmark"


def timestamp(value):
    return int(datetime.fromisoformat(value).timestamp() * 1000) if value else None


def trial_record(path, result):
    config = result.get("config") or {}
    agent = config.get("agent") or {}
    info = result.get("agent_info") or {}
    source = config.get("source_trial") or {}
    kind = source.get("action", "trial")
    for prefix in ("check", "analyze"):
        if result["task_name"].startswith(prefix + "-"):
            kind = prefix
    rewards = (result.get("verifier_result") or {}).get("rewards") or {}
    metrics = {key: float(value) for key, value in rewards.items()
               if isinstance(value, (int, float)) and math.isfinite(value)}
    start, end = timestamp(result.get("started_at")), timestamp(result.get("finished_at"))
    if start is not None and end is not None:
        metrics["duration_seconds"] = (end - start) / 1000
    # Regrade carries the source agent_result; do not count its model usage a second time.
    if kind != "regrade":
        usage = result.get("agent_result") or {}
        for key in ("cost_usd", "n_input_tokens", "n_output_tokens", "n_cache_tokens"):
            if isinstance(usage.get(key), (int, float)) and math.isfinite(usage[key]):
                metrics["harbor_" + key] = usage[key]
    error = result.get("exception_info")
    outcome = ("error" if error else "pass" if rewards.get("reward") == 1 else
               "fail" if rewards else "ungraded")
    params = {
        "task": result["task_name"], "dataset": result.get("source"),
        "agent": info.get("name", agent.get("name")),
        "model": (info.get("model_info") or {}).get("name", agent.get("model_name")),
        "agent_version": info.get("version"),
        "reasoning_effort": (agent.get("kwargs") or {}).get("reasoning_effort"),
        "user_model": (config.get("user_agent") or {}).get("model_name"),
        "task_checksum": result.get("task_checksum"), "kind": kind,
    }
    tags = {"harbor.job": path.parent.name, "harbor.trial": path.name,
            "harbor.path": str(path), "harbor.outcome": outcome,
            "harbor.trial_id": result.get("id") or str(path),
            "harbor.source_trial_id": source.get("trial_id", ""),
            "harbor.exception_type": (error or {}).get("exception_type", "")}
    manifest = ROOT / "runs/public-manifest.json"
    if manifest.exists():
        for series in json.loads(manifest.read_text()).get("series", []):
            if path.parent.name in series["jobs"]:
                tags["harbor.series"] = series["name"]
                break
    return {"params": {k: str(v) for k, v in params.items() if v is not None},
            "tags": tags, "metrics": metrics, "start": start, "end": end,
            "status": "FAILED" if error else "FINISHED"}


def log_trials(path, *, tracking_uri=None, experiment=None, demo_entry=None, demo_reviews=None):
    from mlflow import MlflowClient
    from mlflow.entities import Metric, Param, RunTag
    from mlflow.exceptions import MlflowException

    path = Path(path).resolve()
    # Accept a trial, a job, or a directory of standalone regrades. Never recurse into repos.
    trials = list(completed_trials(path))
    if not trials:
        raise ValueError(f"No completed Harbor trials in {path}")
    tracking_uri = tracking_uri or os.environ.get("MLFLOW_TRACKING_URI")
    if not tracking_uri:
        (ROOT / ".mlflow").mkdir(exist_ok=True)
        tracking_uri = f"sqlite:///{ROOT / '.mlflow/mlflow.db'}"
    client = MlflowClient(tracking_uri=tracking_uri)
    name = experiment or os.environ.get("MLFLOW_EXPERIMENT_NAME", EXPERIMENT)
    existing = client.get_experiment_by_name(name)
    if existing:
        experiment_id = existing.experiment_id
    else:
        artifacts = (ROOT / (".mlflow/demo/artifacts" if demo_entry else ".mlflow/artifacts")).resolve()
        try:
            experiment_id = client.create_experiment(
                name, artifact_location=artifacts.as_uri() if tracking_uri.startswith("sqlite:")
                else None,
            )
        except MlflowException as error:
            # Two concurrently finishing jobs may create the experiment at the same time.
            if error.error_code != "RESOURCE_ALREADY_EXISTS":
                raise
            experiment_id = client.get_experiment_by_name(name).experiment_id
    public_manifest = ROOT / "runs/public-manifest.json"
    curated_jobs = set()
    if public_manifest.exists():
        curated_jobs = {job["path"] for job in json.loads(public_manifest.read_text())["jobs"]}
    run_ids = []
    for trial, result in trials:
        record = trial_record(trial, result)
        # Published evidence is immutable; fresh metrics belong to the tracking store.
        curated = demo_entry is not None or (trial.parent.is_relative_to(ROOT)
                   and str(trial.parent.relative_to(ROOT)) in curated_jobs)
        computed = collect_metrics(trial, result) if curated else save_metrics(trial, result)
        if demo_entry:
            record["tags"].update({
                "demo.key": demo_entry["key"], "demo.kind": demo_entry["kind"],
                "demo.task_version": demo_entry["task_version"],
                "demo.comparison": demo_entry.get("comparison", ""),
                "demo.purpose": demo_entry["purpose"],
                "harbor.job": demo_entry["viewer_job"],
                "demo.harbor_url": f"http://127.0.0.1:8081/jobs/{demo_entry['viewer_job']}"
                                   f"/trials/{trial.name}",
                "demo.source_path": demo_entry.get("source_path", ""),
            })
            description = [f"**{demo_entry['kind']}** — {demo_entry['purpose']}",
                           f"Task snapshot: `{demo_entry['task_version']}`.",
                           "Functional reward and native review criteria are separate."]
            if record["params"]["kind"] == "regrade":
                description += ["Verifier-only regrade: no new coding agent or synthetic user ran.",
                                f"Source: `{demo_entry.get('source_path', '')}`. "
                                "Selected sources are linked by harbor.source_run_id."]
            elif record["params"].get("user_model"):
                description += ["harbor_* usage is the synthetic user, not the full trial cost. "
                                "Use agent/user/judge role metrics; missing costs are unknown."]
            description += ["Task check cost is shared by all trials of that task version; "
                            "do not sum it across runs. Reports: Artifacts → review/.",
                            f"[Open in Harbor]({record['tags']['demo.harbor_url']})"]
            record["tags"]["mlflow.note.content"] = "\n\n".join(description)
            record["review"] = demo_reviews or {}
            for kind, review in record["review"].items():
                record["tags"]["review." + kind + ".status"] = review.get("status", "pending")
                record["tags"]["review." + kind + ".model"] = review.get("model", "unknown")
                if review.get("report"):
                    report = json.loads((ROOT / review["report"]).read_text())
                    for outcome in ("pass", "fail", "not_applicable"):
                        computed["values"]["review." + kind + "." + outcome] = sum(
                            criterion.get("outcome") == outcome
                            for row in report.get("results", [])
                            for criterion in (row.get("checks") or {}).values())
                    costs = [row.get("cost_usd") for row in report.get("results", [])]
                    if costs and all(isinstance(c, (int, float)) for c in costs):
                        computed["values"]["review." + kind + ".cost_usd"] = sum(costs)

        digest = hashlib.sha256(json.dumps(computed, sort_keys=True).encode()).hexdigest()
        key = hashlib.sha256(record["tags"]["harbor.trial_id"].encode()).hexdigest()
        matches = client.search_runs([experiment_id], f"tags.`harbor.import_key` = '{key}'")
        run = matches[0] if matches else client.create_run(
            experiment_id, start_time=record["start"],
            tags={"mlflow.runName": f"{trial.parent.name}/{trial.name}",
                  "harbor.import_key": key},
        )
        run_id = run.info.run_id
        # A new step makes downward corrections win over old values, including imports
        # that happen in the same millisecond. Unknown formerly-known values become NaN.
        previous_keys = json.loads(run.data.tags.get("harbor.metrics.keys", "[]"))
        revision = int(run.data.tags.get("harbor.metrics.revision", "0"))
        changed = run.data.tags.get("harbor.metrics.sha256") != digest
        if changed:
            revision += 1
            now = int(datetime.now().timestamp() * 1000)
            updated = {k: float("nan") for k in previous_keys if k not in computed["values"]}
            updated.update(computed["values"])
            client.log_batch(run_id, metrics=[Metric(k, v, now, revision)
                                             for k, v in updated.items()])
        record["metrics"].update(computed["values"])
        record["tags"].update({
            "harbor.metrics.keys": json.dumps(sorted(computed["values"])),
            "harbor.metrics.revision": str(revision), "harbor.metrics.sha256": digest,
        })
        client.log_batch(
            run_id, metrics=[Metric(k, v, record["end"], 0)
                             for k, v in record["metrics"].items()
                             if k not in computed["values"] and k not in previous_keys],
            params=[Param(k, v) for k, v in record["params"].items()],
            tags=[RunTag(k, v) for k, v in record["tags"].items()],
        )
        # Deliberately omit raw configs/env, native sessions, and workspace copies.
        client.log_dict(run_id, record, "harbor-summary.json")
        client.log_dict(run_id, computed, "metrics.json")
        if demo_entry:
            client.log_dict(run_id, {"selection": demo_entry, "reviews": demo_reviews},
                            "review/context.json")
            for kind, report in (demo_reviews or {}).items():
                if report.get("report"):
                    client.log_dict(run_id, json.loads((ROOT / report["report"]).read_text()),
                                    f"review/{kind}.json")
        files = [trial / name for name in ("dialogue.md", "answer.txt", "changes.patch",
                                          "analysis.json", "artifacts/check-result.json",
                                          "artifacts/analysis.json")]
        files += sorted((trial / "verifier").glob("*"))
        if demo_entry:
            files += [trial / "result.json", trial / "agent/oracle.txt"]
            files += [p for p in (trial / "artifacts/repo").rglob("*")
                      if p.is_file() and p.suffix in {".py", ".md"}]
        for artifact in files:
            if artifact.is_file() and not artifact.is_symlink():
                if artifact.suffix not in {".json", ".html", ".xml", ".txt", ".md", ".patch", ".py"}:
                    continue
                content = artifact.read_bytes()
                for env_key in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_SESSION_TOKEN"):
                    secret = os.environ.get(env_key)
                    if secret and secret.encode() in content:
                        raise ValueError(f"Credential found in {artifact}; not uploading")
                relative = artifact.relative_to(trial)
                folder = str(relative.parent) if relative.parent != Path(".") else None
                client.log_artifact(run_id, str(artifact), artifact_path=folder)
        trace_id = log_trace(client, tracking_uri, experiment_id, run_id, trial, result, record)
        if "harbor.series" in record["tags"]:
            client.set_trace_tag(trace_id, "harbor.series", record["tags"]["harbor.series"])
        if demo_entry:
            source_run = client.get_run(run_id).data.tags.get("harbor.source_run_id")
            if source_run:
                client.set_tag(run_id, "mlflow.note.content",
                               record["tags"]["mlflow.note.content"] + "\n\n"
                               f"[Open source run](http://127.0.0.1:5002/#/experiments/"
                               f"{experiment_id}/runs/{source_run})")
            client.set_trace_tag(trace_id, "demo.kind", demo_entry["kind"])
            client.set_trace_tag(trace_id, "demo.comparison", demo_entry.get("comparison", ""))
            client.set_trace_tag(trace_id, "review.current", json.dumps(demo_reviews or {}))
        # Completed spans are historical snapshots. Keep the same trace and explicitly
        # expose refreshed metrics in tags instead of silently leaving contradictory totals.
        client.set_trace_tag(trace_id, "harbor.metrics.current", json.dumps(computed["values"]))
        client.set_trace_tag(trace_id, "harbor.metrics.sha256", digest)
        client.set_trace_tag(trace_id, "harbor.metrics.note",
                             "Current metrics: harbor.metrics.current and run artifact metrics.json. "
                             "Span outputs/tool spans are import-time snapshots. harbor_* is raw "
                             "Harbor usage (synthetic user in interactive trials). "
                             "Role costs use agent/user/judge keys.")
        client.set_terminated(run_id, status=record["status"], end_time=record["end"])
        run_ids.append(run_id)
    return run_ids


def log_if_enabled(path):
    if os.environ.get("MLFLOW_TRACKING_URI"):
        try:
            ids = log_trials(path)
            print(f"MLflow: recorded {len(ids)} trial(s) from {path}", flush=True)
        except Exception as error:
            # Tracking must not change or discard a Harbor result; the CLI can retry the import.
            print(f"MLflow recording failed ({error}); retry scripts/track_mlflow.py "
                  "after installing uv sync --extra tracking", file=sys.stderr)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="+", type=Path, help="Saved job or trial directories")
    parser.add_argument("--tracking-uri", help="Default: MLFLOW_TRACKING_URI or local SQLite")
    parser.add_argument("--experiment", help=f"Default: MLFLOW_EXPERIMENT_NAME or {EXPERIMENT}")
    args = parser.parse_args()
    for path in args.paths:
        ids = log_trials(path, tracking_uri=args.tracking_uri, experiment=args.experiment)
        print(f"{path}: {len(ids)} MLflow run(s): {', '.join(ids)}")


if __name__ == "__main__":
    main()
