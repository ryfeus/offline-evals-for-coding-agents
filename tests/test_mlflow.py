"""Exercise real local MLflow storage without Docker, AWS, or model calls."""
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import collect_run  # noqa: E402
import track_mlflow as tracking  # noqa: E402


@pytest.fixture
def store(tmp_path, monkeypatch):
    mlflow = pytest.importorskip("mlflow", reason="Install the tracking extra")
    uri = f"sqlite:///{tmp_path / 'tracking.db'}"
    monkeypatch.setattr(tracking, "ROOT", tmp_path)
    monkeypatch.setenv("MLFLOW_TRACKING_URI", uri)
    monkeypatch.setenv("MLFLOW_EXPERIMENT_NAME", "test-harbor")
    return mlflow.MlflowClient(tracking_uri=uri)


def trial(job, name, reward=1, *, error=None, regrade=False, finished=True):
    path = job / name
    path.mkdir(parents=True)
    result = {
        "id": name, "task_name": "daily-breakdown", "source": "benchmark",
        "started_at": "2026-10-24T10:00:00+00:00",
        "finished_at": "2026-10-24T10:00:05+00:00" if finished else None,
        "agent_info": {"name": "codex", "version": "0.162.1",
                       "model_info": {"name": "us.openai.gpt-6-luna"}},
        "config": {"agent": {"env": {"AWS_SECRET_ACCESS_KEY": "do-not-record"},
                             "kwargs": {"reasoning_effort": "medium"}},
                   "user_agent": {"model_name": "us.openai.gpt-6-luna"}},
        "verifier_result": {"rewards": {"reward": reward}} if reward is not None else None,
        "exception_info": error,
        "agent_result": {"cost_usd": 0.3, "n_input_tokens": 100},
    }
    if regrade:
        result["config"]["source_trial"] = {"action": "regrade", "trial_id": "passed"}
    (path / "result.json").write_text(json.dumps(result))
    return path


def test_saved_trials_idempotency_artifacts_and_outcomes(tmp_path, store):
    job = tmp_path / "job"
    passed = trial(job, "passed")
    trial(job, "functional-failure", 0)
    trial(job, "infrastructure", None, error={"exception_type": "EnvironmentStartError"})
    regrade = trial(job, "regraded", 0, regrade=True)
    trial(job, "pending", finished=False)
    (job / "result.json").write_text('{"stats": {}}')
    (passed / "dialogue.md").write_text("Customer conversation")
    (passed / "agent").mkdir()
    (passed / "agent/settings.json").write_text('{"secret":"do-not-record"}')
    (regrade / "verifier").mkdir()
    (regrade / "verifier/pagination-invariance.json").write_text(json.dumps({
        "totals_cents": [16000, 17000], "equal": False,
    }))
    original = (passed / "result.json").read_bytes()
    ids = tracking.log_trials(job)
    assert len(ids) == 4
    (passed / "analysis.json").write_text('{"summary":"Later analysis"}')
    assert tracking.log_trials(job) == ids  # Refresh, not duplicate.
    runs = store.search_runs([store.get_experiment_by_name("test-harbor").experiment_id])
    assert len(runs) == 4
    by_name = {r.data.tags["harbor.trial"]: r for r in runs}
    assert by_name["passed"].data.metrics["reward"] == 1
    assert by_name["functional-failure"].info.status == "FINISHED"
    assert by_name["functional-failure"].data.tags["harbor.outcome"] == "fail"
    assert by_name["infrastructure"].info.status == "FAILED"
    assert "reward" not in by_name["infrastructure"].data.metrics
    assert by_name["regraded"].data.tags["harbor.source_trial_id"] == "passed"
    assert "harbor_cost_usd" not in by_name["regraded"].data.metrics
    assert by_name["regraded"].data.metrics["pagination_many_pages_usd"] == 170
    run = by_name["passed"]
    assert run.data.params["user_model"] == "us.openai.gpt-6-luna"
    assert run.data.metrics["duration_seconds"] == 5
    artifacts = {p.path for p in store.list_artifacts(run.info.run_id)}
    assert artifacts == {"harbor-summary.json", "metrics.json", "dialogue.md", "analysis.json"}
    summary = Path(store.download_artifacts(run.info.run_id, "harbor-summary.json")).read_text()
    assert "do-not-record" not in summary and "AWS_SECRET_ACCESS_KEY" not in summary
    assert (passed / "result.json").read_bytes() == original
    traces = store.search_traces(locations=[run.info.experiment_id])
    assert len(traces) == 4
    for saved_run in runs:
        trace, = store.search_traces(locations=[run.info.experiment_id],
                                    run_id=saved_run.info.run_id)
        assert trace.info.trace_id == saved_run.data.tags["harbor.trace_id"]
        assert (str(trace.info.state) == "ERROR") == (saved_run.info.status == "FAILED")
    assert by_name["regraded"].data.tags["harbor.source_run_id"] == run.info.run_id
    regraded_trace = store.get_trace(by_name["regraded"].data.tags["harbor.trace_id"])
    assert {s.name for s in regraded_trace.data.spans} == {"regrade: daily-breakdown", "verifier"}


def test_public_conversation_tools_and_native_run_link(tmp_path, store, monkeypatch):
    import mlflow

    path = trial(tmp_path / "job", "conversation")
    (path / "agent").mkdir()
    (path / "agent/bridge-trajectory.json").write_text(json.dumps({
        "session": {"state": {"messages": [
            {"User": {"content": [{"Text": "Please group by day"}]}},
            {"Agent": {"content": [{"Thinking": "private reasoning"},
                                   {"ToolUse": {"id": "call-1", "name": "read_file",
                                                "input": {"path": "report.py"}}},
                                   {"Text": "Done"}]}},
        ]}},
        "history": [{"params": {"update": {"sessionUpdate": "tool_call_update",
                                             "toolCallId": "call-1", "rawOutput": "file text"}}}],
    }))
    previous = mlflow.get_tracking_uri()
    run_id, = tracking.log_trials(path, tracking_uri=store.tracking_uri)
    assert mlflow.get_tracking_uri() == previous
    trace = store.get_trace(store.get_run(run_id).data.tags["harbor.trace_id"])
    spans = {s.name: s for s in trace.data.spans}
    assert spans["conversation"].outputs["messages"] == [
        {"role": "user", "content": "Please group by day"},
        {"role": "assistant", "content": "Done"},
    ]
    assert spans["read_file"].inputs == {"path": "report.py"}
    assert spans["read_file"].outputs == "file text"
    assert spans["read_file"].start_time_ns == spans["read_file"].end_time_ns
    assert spans["read_file"].attributes["harbor.timing"] == "unavailable"
    assert "private reasoning" not in trace.to_json()
    assert "do-not-record" not in trace.to_json()
    monkeypatch.setenv("AWS_SESSION_TOKEN", "file text")
    # The existing trace is reused even if the local export subsequently changes.
    assert tracking.log_trials(path) == [run_id]


def test_native_atif_conversation(tmp_path):
    from harbor_traces import conversation

    (tmp_path / "agent").mkdir()
    (tmp_path / "agent/trajectory.json").write_text(json.dumps({"steps": [
        {"source": "system", "message": "private setup"},
        {"source": "user", "message": "Check this task"},
        {"source": "agent", "message": "Checked", "tool_calls": [
            {"function_name": "shell", "tool_call_id": "a", "arguments": {"cmd": "ls"}},
        ], "observation": {"results": [{"source_call_id": "a", "content": "README.md"}]}},
    ]}))
    messages, calls = conversation(tmp_path)
    assert [m["content"] for m in messages] == ["Check this task", "Checked"]
    assert calls == [{"id": "a", "name": "shell", "inputs": {"cmd": "ls"}, "outputs": "README.md"}]


def test_collection_records_when_enabled(tmp_path, store):
    job = tmp_path / "job"
    trial(job, "collected")
    collect_run.collect(job)
    experiment = store.get_experiment_by_name("test-harbor")
    assert len(store.search_runs([experiment.experiment_id])) == 1


def test_native_review_criteria_are_separate_from_reward(tmp_path, store):
    path = trial(tmp_path / "reviews", "review")
    result = json.loads((path / "result.json").read_text())
    result["task_name"] = "check-daily-breakdown"
    (path / "result.json").write_text(json.dumps(result))
    (path / "artifacts").mkdir()
    (path / "artifacts/check-result.json").write_text(json.dumps({
        "coverage": {"outcome": "fail"}, "schema": {"outcome": "pass"},
    }))
    run_id, = tracking.log_trials(path)
    data = store.get_run(run_id).data
    assert data.params["kind"] == "check"
    assert data.metrics["reward"] == data.metrics["review_fail"] == 1


def test_tracking_disabled_or_unavailable_does_not_change_collection(monkeypatch, capsys):
    monkeypatch.delenv("MLFLOW_TRACKING_URI", raising=False)
    calls = []

    def unavailable(path):
        calls.append(path)
        raise ConnectionError("local server unavailable")

    monkeypatch.setattr(tracking, "log_trials", unavailable)
    tracking.log_if_enabled(Path("job"))
    assert not calls
    monkeypatch.setenv("MLFLOW_TRACKING_URI", "http://127.0.0.1:5001")
    tracking.log_if_enabled(Path("job"))
    assert len(calls) == 1
    assert "MLflow recording failed" in capsys.readouterr().err


def test_recompute_updates_metrics_without_replacing_run_or_trace(tmp_path, store):
    import math

    path = trial(tmp_path / "job", "recompute")
    (path / "agent").mkdir()
    trajectory = path / "agent/trajectory.json"
    data = {"steps": [{"source": "agent", "llm_call_count": 2, "tool_calls": [
        {"tool_call_id": key, "function_name": "shell"} for key in ("a", "b", "c")]}]}
    trajectory.write_text(json.dumps(data))
    run_id, = tracking.log_trials(path)
    first = store.get_run(run_id)
    assert first.data.metrics["agent.tool_calls"] == 3
    data["steps"][0]["tool_calls"] = data["steps"][0]["tool_calls"][:1]
    trajectory.write_text(json.dumps(data))
    assert tracking.log_trials(path) == [run_id]
    second = store.get_run(run_id)
    assert second.data.metrics["agent.tool_calls"] == 1  # Downward correction wins.
    assert first.data.tags["harbor.trace_id"] == second.data.tags["harbor.trace_id"]
    trace = store.get_trace(second.data.tags["harbor.trace_id"])
    assert json.loads(trace.info.tags["harbor.metrics.current"])["agent.tool_calls"] == 1
    assert "snapshots" in trace.info.tags["harbor.metrics.note"]
    assert trace.info.tags["harbor.metrics.sha256"] == second.data.tags["harbor.metrics.sha256"]
    assert len(store.search_traces(locations=[first.info.experiment_id], run_id=run_id)) == 1
    trajectory.unlink()
    tracking.log_trials(path)
    assert math.isnan(store.get_run(run_id).data.metrics["agent.tool_calls"])
    assert "agent.tool_calls" not in json.loads((path / "metrics.json").read_text())["values"]
    assert store.get_run(run_id).data.metrics["reward"] == 1


def test_curated_import_keeps_evidence_immutable_and_restores_series(tmp_path, store):
    job = tmp_path / "runs/curated-job"
    saved = trial(job, "saved")
    (saved / "metrics.json").write_text('{"historical": true}\n')
    (tmp_path / "runs/public-manifest.json").write_text(json.dumps({
        "jobs": [{"path": "runs/curated-job"}],
        "series": [{"name": "demo-series", "jobs": ["curated-job"]}],
    }))
    before = {p.name: p.read_bytes() for p in saved.iterdir()}
    ids = tracking.log_trials(job)
    assert tracking.log_trials(job) == ids
    assert {p.name: p.read_bytes() for p in saved.iterdir()} == before
    run = store.get_run(ids[0])
    assert run.data.tags["harbor.series"] == "demo-series"
    trace = store.get_trace(run.data.tags["harbor.trace_id"])
    assert trace.info.tags["harbor.series"] == "demo-series"
    metrics = json.loads(Path(store.download_artifacts(ids[0], "metrics.json")).read_text())
    assert metrics["values"]["reward"] == 1


def test_demo_import_separates_roles_reviews_and_preserves_evidence(tmp_path, store):
    saved = trial(tmp_path / "job", "selected")
    (saved / "artifacts/repo").mkdir(parents=True)
    (saved / "artifacts/repo/new_module.py").write_text("value = 42\n")
    (saved / "user-agent").mkdir()
    (saved / "user-agent/trajectory.json").write_text(json.dumps({
        "steps": [{"source": "agent", "message": "Customer requirement"}],
    }))
    original = {str(p.relative_to(saved)): p.read_bytes() for p in saved.rglob("*")
                if p.is_file()}
    entry = {"key": "demo", "kind": "agent", "task_version": "v1", "purpose": "example",
             "viewer_job": "demo-job", "comparison": "daily-four-models"}
    reviews = {"task_check": {"status": "completed", "model": "reviewer"},
               "analyze": {"status": "completed", "model": "reviewer"}}
    ids = tracking.log_trials(saved, demo_entry=entry, demo_reviews=reviews)
    assert any(a.path == "artifacts/repo/new_module.py"
               for a in store.list_artifacts(ids[0], "artifacts/repo"))
    first = store.get_trace(store.get_run(ids[0]).data.tags["harbor.trace_id"])
    assert {s.name for s in first.data.spans} >= {"synthetic user", "review (post-hoc)", "verifier"}
    assert tracking.log_trials(saved, demo_entry=entry, demo_reviews=reviews) == ids
    second = store.get_trace(store.get_run(ids[0]).data.tags["harbor.trace_id"])
    assert [s.span_id for s in second.data.spans] == [s.span_id for s in first.data.spans]
    assert {str(p.relative_to(saved)): p.read_bytes() for p in saved.rglob("*")
            if p.is_file()} == original
    assert store.get_run(ids[0]).data.tags["demo.comparison"] == "daily-four-models"
