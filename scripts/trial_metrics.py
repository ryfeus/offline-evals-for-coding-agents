"""Recompute small, evidence-backed metrics from saved Harbor trials. No MLflow needed."""
import argparse
from datetime import datetime
import json
import math
from pathlib import Path

from harbor_traces import trajectory_tools


def trial_kind(result):
    source = (result.get("config") or {}).get("source_trial") or {}
    if source.get("action") == "regrade":
        return "regrade"
    return next((k for k in ("check", "analyze")
                 if result.get("task_name", "").startswith(k + "-")), "trial")


def number(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def add(report, name, value, source, **details):
    if number(value):
        report["values"][name] = value
        report["sources"][name] = {"source": source, **details}
    else:
        report["notes"][name] = "No valid recorded value"


def load(path):
    return json.loads(path.read_text()) if path.is_file() else None


def normalized_model(model):
    # Bedrock inference-profile prefixes differ from native CLI model names.
    model = model or ""
    for prefix in ("us.", "eu.", "global.", "apac.", "anthropic.", "openai."):
        model = model.removeprefix(prefix)
    return model


def trajectory_complete(data, bridge=False):
    if data.get("truncated") or data.get("incomplete"):
        return False
    if bridge:
        state = data.get("session", {}).get("state", {})
        return bool(state.get("closed") and state.get("messages")
                    and not state.get("truncated") and not state.get("incomplete"))
    steps = data.get("steps")
    total = (data.get("final_metrics") or {}).get("total_steps")
    return bool(steps) and (total is None or total == len(steps))


def phase_metrics(path, result, report):
    for phase, name in (("agent_execution", "execution.duration_s"),
                        ("verifier", "verifier.duration_s")):
        if phase == "agent_execution" and trial_kind(result) == "regrade":
            continue
        timing = result.get(phase) or {}
        if timing.get("started_at") and timing.get("finished_at"):
            seconds = (datetime.fromisoformat(timing["finished_at"]) -
                       datetime.fromisoformat(timing["started_at"])).total_seconds()
            add(report, name, seconds, f"result.json:{phase}")
        else:
            report["notes"][name] = "Phase timestamps absent or incomplete"


def reward_metrics(path, result, report):
    for key, value in ((result.get("verifier_result") or {}).get("rewards") or {}).items():
        add(report, key, value, f"result.json:verifier_result.rewards.{key}")


def verifier_metrics(path, result, report):
    kind = trial_kind(result)
    pagination = path / "verifier/pagination-invariance.json"
    if pagination.exists():
        data = json.loads(pagination.read_text())
        for label, cents in zip(("one_page", "many_pages"), data.get("totals_cents", [])):
            if isinstance(cents, (int, float)):
                add(report, f"pagination_{label}_usd", cents / 100,
                    "verifier/pagination-invariance.json:totals_cents")
        add(report, "pagination_equal", int(data.get("equal", False)),
            "verifier/pagination-invariance.json:equal")
    duplicate = load(path / "verifier/duplicate-summary.json")
    if duplicate:
        for dataset in ("unique", "duplicate"):
            cents = (duplicate.get(dataset) or {}).get("total")
            if number(cents):
                add(report, "duplicate." + dataset + "_usd", cents / 100,
                    "verifier/duplicate-summary.json:" + dataset + ".total")
        for key, value in duplicate.items():
            if isinstance(value, bool):
                add(report, "duplicate." + key, int(value), "verifier/duplicate-summary.json")
            elif number(value):
                add(report, "duplicate." + key, value, "verifier/duplicate-summary.json")
    review = path / "artifacts" / ("check-result.json" if kind == "check" else "analysis.json")
    if kind in {"check", "analyze"} and review.exists():
        data = json.loads(review.read_text())
        criteria = data if kind == "check" else data.get("checks", {})
        for outcome in ("pass", "fail", "not_applicable"):
            add(report, "review_" + outcome, sum(
                item.get("outcome") == outcome for item in criteria.values()
            ), str(review.relative_to(path)))


def call_metrics(path, result, report):
    if trial_kind(result) == "regrade":
        report["notes"]["agent"] = "Regrade: source calls and usage are not new work"
        return
    bridge = (path / "agent/bridge-trajectory.json").is_file()
    relative = "agent/bridge-trajectory.json" if bridge else "agent/trajectory.json"
    data = load(path / relative)
    if not data or not trajectory_complete(data, bridge):
        report["notes"]["agent.tool_calls"] = "Trajectory absent or incomplete; count unknown"
        report["notes"]["agent.llm_calls"] = "Trajectory absent or incomplete; count unknown"
        return
    calls = trajectory_tools(data, bridge=bridge)
    unidentified = bridge and any(not call.get("id") for call in calls)
    if unidentified:
        report["notes"]["agent.tool_calls"] = "Bridge records without call IDs cannot be deduplicated"
    else:
        add(report, "agent.tool_calls", len(calls), relative, completeness="complete",
            method="Unique call IDs; calls without IDs counted individually")
    steps = [s for s in data.get("steps", []) if s.get("source") == "agent"]
    explicit = [s.get("llm_call_count") for s in steps]
    if not bridge and explicit and all(type(n) is int and n >= 0 for n in explicit):
        add(report, "agent.llm_calls", sum(explicit), relative + ":steps[].llm_call_count")
    else:
        report["notes"]["agent.llm_calls"] = "Explicit LLM call counts absent or incomplete"


def role_usage(path, result, report, role):
    if trial_kind(result) == "regrade":
        return
    config = result.get("config") or {}
    interactive = (bool(config.get("user_agent"))
                   or (path / "agent/bridge-trajectory.json").exists()
                   or (path / "user-agent/trajectory.json").exists())
    if role == "user" and not interactive:
        return
    folder = "agent" if role == "agent" else "user-agent"
    relative = folder + "/trajectory.json"
    data = load(path / relative)
    target = (config.get("agent" if role == "agent" else "user_agent") or {}).get("model_name")
    if role == "agent":
        target = ((result.get("agent_info") or {}).get("model_info") or {}).get("name", target)
    values, fields, cost_sources, estimated = {}, {}, [], None
    model = target
    if data:
        model = (data.get("agent") or {}).get("model_name")
        if target and model and normalized_model(target) != normalized_model(model):
            report["notes"][role + ".cost_usd"] = "Trajectory model does not match configured role"
            return
        if not trajectory_complete(data):
            report["notes"][role + ".cost_usd"] = "Incomplete trajectory usage"
            return
        values = data.get("final_metrics") or {}
        fields = {"cost_usd": "total_cost_usd", "input_tokens": "total_prompt_tokens",
                  "output_tokens": "total_completion_tokens", "cached_tokens": "total_cached_tokens"}
        relative += ":final_metrics"
        cost_sources = [(values.get("extra") or {}).get("cost_source")]
        estimated = (values.get("extra") or {}).get("cost_is_estimated")
        cost_sources += [((s.get("metrics") or {}).get("extra") or {}).get("cost_source")
                         for s in data.get("steps", []) if s.get("source") == "agent"]
    elif (role == "user" and interactive) or (role == "agent" and not interactive):
        # Harbor 0.24 runs (user_agent or agent) into AgentContext. In interactive
        # trials the top-level cost therefore belongs to the user, even for equal models.
        usage = result.get("agent_result") or {}
        models = list((usage.get("model_usage") or {}).keys())
        if models and target and any(normalized_model(m) != normalized_model(target) for m in models):
            report["notes"][role + ".cost_usd"] = "Harbor usage model does not match role"
            return
        values = usage
        fields = {"cost_usd": "cost_usd", "input_tokens": "n_input_tokens",
                  "output_tokens": "n_output_tokens", "cached_tokens": "n_cache_tokens"}
        relative = "result.json:agent_result"
        cost_sources = [(usage.get("metadata") or {}).get("cost_source")]
    for name, field in fields.items():
        if number(values.get(field)):
            sources = sorted({s for s in cost_sources if s})
            details = {"model": model, "completeness": "recorded role total"}
            if name == "cost_usd":
                details.update(cost_sources=sources,
                               estimated=True if any("estimate" in s for s in sources)
                               else estimated)
            add(report, role + "." + name, values[field], relative + "." + field, **details)
    if role + ".cost_usd" not in report["values"]:
        report["notes"][role + ".cost_usd"] = "No recorded role cost; no price calculation performed"
    # Bridge counters have adapter-specific semantics. Keep them out of normalized token
    # columns until they can be interpreted consistently across Codex and Claude Code.
    if role == "agent" and interactive and not data:
        report["notes"]["agent.tokens"] = "Bridge counters are adapter-specific; retained in raw export"


def agent_usage(path, result, report):
    role_usage(path, result, report, "agent")


def user_usage(path, result, report):
    role_usage(path, result, report, "user")


def judge_metrics(path, result, report):
    data = load(path / "judge.json")
    if not data:
        report["notes"]["judge"] = "No saved judge result; cost unknown, not zero"
        return
    # A regrade may contain copied judge artifacts. Only accept an explicit binding
    # written by our judge runner for this trial, never file mtimes or inherited usage.
    if trial_kind(result) == "regrade" and (not data.get("trial_id")
                                           or data["trial_id"] != result.get("id")):
        report["notes"]["judge"] = "Regrade judge artifact not bound to this trial; ignored"
        return
    if data.get("status") == "ok":
        add(report, "judge.explanation_score", data.get("score"), "judge.json:score")
    usage = data.get("usage") or {}
    cost = data.get("cost_usd", usage.get("cost_usd"))
    add(report, "judge.cost_usd", cost, "judge.json:cost_usd or usage.cost_usd",
        model=data.get("model"), estimated=data.get("cost_is_estimated"))
    for field, name in (("inputTokens", "input_tokens"), ("outputTokens", "output_tokens")):
        if number(usage.get(field)):
            add(report, "judge." + name, usage[field], "judge.json:usage." + field)


COLLECTORS = (reward_metrics, phase_metrics, verifier_metrics, call_metrics,
              agent_usage, user_usage, judge_metrics)


def collect_metrics(trial_dir, result):
    report = {"schema_version": 1, "kind": trial_kind(result),
              "values": {}, "sources": {}, "notes": {}}
    source = (result.get("config") or {}).get("source_trial") or {}
    if source.get("trial_id"):
        report["source_trial_id"] = source["trial_id"]
    for collect in COLLECTORS:
        try:
            collect(Path(trial_dir), result, report)
        except Exception as error:
            # Optional diagnostics must never overwrite Harbor's reward or hide the trial.
            report["notes"][collect.__name__] = f"Could not compute: {type(error).__name__}"
    return report


def save_metrics(path, result):
    report = collect_metrics(path, result)
    (Path(path) / "metrics.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    return report


def completed_trials(path):
    path = Path(path).resolve()
    for candidate in [path / "result.json", *sorted(path.glob("*/result.json"))]:
        if candidate.is_file():
            result = json.loads(candidate.read_text())
            if result.get("task_name") and result.get("finished_at"):
                yield candidate.parent, result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="+", type=Path)
    for root in parser.parse_args().paths:
        for trial, result in completed_trials(root):
            save_metrics(trial, result)
            print(trial / "metrics.json")
