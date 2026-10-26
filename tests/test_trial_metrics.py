"""Saved evidence only: counting, role attribution and standalone collection."""
import json
from pathlib import Path
import subprocess
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from trial_metrics import collect_metrics, save_metrics  # noqa: E402


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data))


def result(interactive=False):
    return {
        "id": "trial", "task_name": "daily-breakdown", "finished_at": "2026-10-24T10:00:05Z",
        "config": {"agent": {"model_name": "us.openai.gpt-6-luna"},
                   "user_agent": {"model_name": "us.anthropic.claude-sonnet-5-5"}
                   if interactive else None},
        "agent_execution": {"started_at": "2026-10-24T10:00:00Z",
                            "finished_at": "2026-10-24T10:00:04Z"},
        "verifier": {"started_at": "2026-10-24T10:00:04Z",
                     "finished_at": "2026-10-24T10:00:05Z"},
        "agent_result": {"cost_usd": 9, "model_usage": {
            "claude-sonnet-5-5" if interactive else "us.openai.gpt-6-luna": {"cost_usd": 9}}},
        "verifier_result": {"rewards": {"reward": 1}},
    }


def atif(model="us.openai.gpt-6-luna", cost=0.2):
    return {
        "agent": {"model_name": model},
        "steps": [
            {"source": "agent", "llm_call_count": 1, "tool_calls": [
                {"tool_call_id": "a", "function_name": "shell",
                 "arguments": {"cmd": "pwd; ls; pytest"}}]},
            {"source": "agent", "llm_call_count": 1, "tool_calls": [
                {"tool_call_id": "a", "function_name": "shell"},
                {"tool_call_id": "b", "function_name": "shell"}],
             "observation": {"results": [{"source_call_id": "b", "content": "error"}]}},
        ],
        "final_metrics": {"total_steps": 2, "total_cost_usd": cost,
                          "total_prompt_tokens": 100, "total_cached_tokens": 40,
                          "extra": {"cost_source": "litellm_estimate"}},
    }


def test_atif_counts_usage_and_durations(tmp_path):
    data = atif()
    write(tmp_path / "agent/trajectory.json", data)
    metrics = collect_metrics(tmp_path, result())
    values = metrics["values"]
    assert values["agent.tool_calls"] == values["agent.llm_calls"] == 2
    assert values["agent.cost_usd"] == 0.2  # Not 9.2 from duplicate result/model_usage.
    assert values["agent.input_tokens"] == 100
    assert values["execution.duration_s"] == 4 and values["verifier.duration_s"] == 1
    assert metrics["sources"]["agent.cost_usd"]["estimated"] is True
    data["steps"][1].pop("llm_call_count")
    write(tmp_path / "agent/trajectory.json", data)
    assert "agent.llm_calls" not in collect_metrics(tmp_path, result())["values"]


def test_bridge_deduplicates_messages_calls_and_failed_updates(tmp_path):
    write(tmp_path / "agent/bridge-trajectory.json", {
        "session": {"state": {"closed": True, "messages": [
            {"Agent": {"content": [{"ToolUse": {"id": "a", "name": "shell"}}]}},
        ]}},
        "history": [{"params": {"update": update}} for update in [
            {"sessionUpdate": "tool_call", "toolCallId": "a"},
            {"sessionUpdate": "tool_call_update", "toolCallId": "a", "status": "completed"},
            {"sessionUpdate": "tool_call", "toolCallId": "b"},
            {"sessionUpdate": "tool_call_update", "toolCallId": "b", "status": "failed"},
            {"sessionUpdate": "tool_call_update", "toolCallId": "b", "status": "failed"},
        ]],
    })
    metrics = collect_metrics(tmp_path, result(interactive=True))
    assert metrics["values"]["agent.tool_calls"] == 2
    assert "agent.llm_calls" not in metrics["values"]
    assert "agent.cost_usd" not in metrics["values"]
    assert metrics["values"]["user.cost_usd"] == 9  # Harbor interactive fallback.


@pytest.mark.parametrize("data", [None, {}, {"steps": []},
                                  {**atif(), "truncated": True},
                                  {**atif(), "final_metrics": {"total_steps": 3}}])
def test_missing_or_incomplete_trajectory_is_unknown(tmp_path, data):
    if data is not None:
        write(tmp_path / "agent/trajectory.json", data)
    metrics = collect_metrics(tmp_path, result())
    assert "agent.tool_calls" not in metrics["values"]
    assert "agent.llm_calls" not in metrics["values"]
    assert "agent.tool_calls" in metrics["notes"]


def test_interactive_cost_is_owned_by_trajectory_role(tmp_path):
    write(tmp_path / "user-agent/trajectory.json", atif("claude-sonnet-5-5", 0.0144776))
    metrics = collect_metrics(tmp_path, result(interactive=True))
    assert metrics["values"]["user.cost_usd"] == 0.0144776
    assert "agent.cost_usd" not in metrics["values"]
    assert "agent.tool_calls" not in metrics["values"]  # User tools aren't coding-agent tools.
    assert metrics["sources"]["user.cost_usd"]["model"] == "claude-sonnet-5-5"


def test_regrade_ignores_inherited_usage_and_judge(tmp_path):
    saved = result(interactive=True)
    saved["config"]["source_trial"] = {"action": "regrade", "trial_id": "source"}
    write(tmp_path / "agent/trajectory.json", atif())
    write(tmp_path / "user-agent/trajectory.json", atif("claude-sonnet-5-5"))
    verdict = {"status": "ok", "score": 2, "cost_usd": 0.1, "trial_id": "source"}
    write(tmp_path / "judge.json", verdict)
    metrics = collect_metrics(tmp_path, saved)
    assert metrics["values"] == {"reward": 1, "verifier.duration_s": 1}
    assert metrics["kind"] == "regrade" and metrics["source_trial_id"] == "source"
    verdict["trial_id"] = "trial"
    write(tmp_path / "judge.json", verdict)
    assert collect_metrics(tmp_path, saved)["values"]["judge.cost_usd"] == 0.1


def test_judge_score_without_invented_cost_and_metric_failure(tmp_path):
    write(tmp_path / "judge.json", {"status": "ok", "score": 2,
                                    "usage": {"inputTokens": 50, "outputTokens": 10}})
    (tmp_path / "agent").mkdir()
    (tmp_path / "agent/trajectory.json").write_text("broken JSON")
    metrics = collect_metrics(tmp_path, result())
    assert metrics["values"]["reward"] == 1
    assert metrics["values"]["judge.explanation_score"] == 2
    assert "judge.cost_usd" not in metrics["values"]
    assert metrics["notes"]["call_metrics"] == "Could not compute: JSONDecodeError"


def test_standalone_without_site_packages_preserves_source(tmp_path):
    write(tmp_path / "result.json", result())
    write(tmp_path / "agent/trajectory.json", atif())
    before = {p: p.read_bytes() for p in tmp_path.rglob("*.json")}
    script = Path(__file__).resolve().parents[1] / "scripts/trial_metrics.py"
    # -S disables site packages, including MLflow. Only the standard library is available.
    subprocess.run([sys.executable, "-S", str(script), str(tmp_path)], check=True)
    saved = json.loads((tmp_path / "metrics.json").read_text())
    assert saved["schema_version"] == 1 and saved["values"]["agent.tool_calls"] == 2
    assert all(p.read_bytes() == data for p, data in before.items())
    assert save_metrics(tmp_path, result()) == saved


def test_bridge_without_call_ids_is_unknown(tmp_path):
    write(tmp_path / "agent/bridge-trajectory.json", {
        "session": {"state": {"closed": True, "messages": [
            {"Agent": {"content": [{"ToolUse": {"name": "shell"}}]}},
        ]}},
        "history": [{"params": {"update": {"sessionUpdate": "tool_call_update"}}}],
    })
    metrics = collect_metrics(tmp_path, result(interactive=True))
    assert "agent.tool_calls" not in metrics["values"]
    assert "deduplicated" in metrics["notes"]["agent.tool_calls"]


def test_collector_writes_metrics_with_tracking_disabled(tmp_path, monkeypatch):
    import collect_run

    monkeypatch.delenv("MLFLOW_TRACKING_URI", raising=False)
    trial_dir = tmp_path / "job" / "trial"
    write(trial_dir / "result.json", result())
    collect_run.collect(trial_dir.parent)
    assert json.loads((trial_dir / "metrics.json").read_text())["values"]["reward"] == 1
