"""Import saved Harbor evidence as run-linked MLflow traces, without model calls."""
from datetime import datetime
import hashlib
import json
import os
import threading

# MLflow's imperative tracing API uses the process-wide tracking URI.
_TRACE_LOCK = threading.RLock()


def nanoseconds(value):
    return int(datetime.fromisoformat(value).timestamp() * 1_000_000_000)


def trajectory_tools(data, *, bridge=False):
    """One entry per call ID, including failed calls and status-only exports."""
    calls = []
    if bridge:
        state = data.get("session", {}).get("state", {})
        for message in state.get("messages", []):
            for block in message.get("Agent", {}).get("content", []):
                if "ToolUse" in block:
                    tool = block["ToolUse"]
                    calls.append({"id": tool.get("id"), "name": tool.get("name", "tool"),
                                  "inputs": tool.get("input"), "outputs": None})
        for event in data.get("history", []):
            update = (event.get("params") or {}).get("update", {})
            if update.get("sessionUpdate") in {"tool_call", "tool_call_update"}:
                calls.append({"id": update.get("toolCallId"),
                              "name": update.get("name") or update.get("title") or "tool",
                              "inputs": update.get("rawInput"),
                              "outputs": update.get("rawOutput", update.get("content"))})
    else:
        for step in data.get("steps", []):
            if step.get("source") != "agent":
                continue
            outputs = {item.get("source_call_id"): item.get("content")
                       for item in (step.get("observation") or {}).get("results", [])}
            for tool in step.get("tool_calls") or []:
                calls.append({"id": tool.get("tool_call_id"),
                              "name": tool.get("function_name", "tool"),
                              "inputs": tool.get("arguments"),
                              "outputs": outputs.get(tool.get("tool_call_id"))})
    unique, by_id = [], {}
    for call in calls:
        call_id = call.get("id")
        if call_id and call_id in by_id:
            previous = by_id[call_id]
            for key in ("inputs", "outputs"):
                if call.get(key):
                    previous[key] = call[key]
        else:
            unique.append(call)
            if call_id:
                by_id[call_id] = call
    return unique


def conversation(path):
    """Read public messages and tool calls; never import reasoning or raw sessions."""
    messages = []
    bridge = path / "agent/bridge-trajectory.json"
    if bridge.is_file():
        data = json.loads(bridge.read_text())
        for message in data["session"]["state"].get("messages", []):
            for role, body in message.items():
                if role in {"User", "Agent"}:
                    for block in body.get("content", []):
                        if "Text" in block:
                            messages.append({"role": "user" if role == "User" else "assistant",
                                             "content": block["Text"]})
        calls = trajectory_tools(data, bridge=True)
    else:
        trajectory = path / "agent/trajectory.json"
        if not trajectory.is_file():
            return [], []
        data = json.loads(trajectory.read_text())
        for step in data.get("steps", []):
            if step.get("source") in {"user", "agent"} and step.get("message"):
                messages.append({"role": "user" if step["source"] == "user" else "assistant",
                                 "content": step["message"]})
        calls = trajectory_tools(data)
    return messages, calls


def log_trace(client, tracking_uri, experiment_id, run_id, path, result, record):
    import mlflow

    with _TRACE_LOCK:
        # Search by native run association, so a retry after an interrupted import is safe.
        existing = client.search_traces(locations=[experiment_id], run_id=run_id)
        if existing:
            trace_id = existing[0].info.trace_id
        else:
            previous_uri = mlflow.get_tracking_uri()
            previous_env = os.environ.get("MLFLOW_TRACKING_URI")
            try:
                mlflow.set_tracking_uri(tracking_uri)
                trace_id = create_trace(client, experiment_id, run_id, path, result, record)
                mlflow.flush_trace_async_logging()
                client.get_trace(trace_id)  # Do not mark an asynchronously failed upload complete.
            finally:
                mlflow.set_tracking_uri(previous_uri)
                if previous_env is None:
                    os.environ.pop("MLFLOW_TRACKING_URI", None)
                else:
                    os.environ["MLFLOW_TRACKING_URI"] = previous_env
        client.set_tag(run_id, "harbor.trace_id", trace_id)
        source_id = record["tags"]["harbor.source_trial_id"]
        if source_id:
            key = hashlib.sha256(source_id.encode()).hexdigest()
            sources = client.search_runs([experiment_id], f"tags.`harbor.import_key` = '{key}'")
            if sources:
                source_run_id = sources[0].info.run_id
                client.set_tag(run_id, "harbor.source_run_id", source_run_id)
                client.set_trace_tag(trace_id, "harbor.source_run_id", source_run_id)
        return trace_id


def create_trace(client, experiment_id, run_id, path, result, record):
    regrade = record["params"]["kind"] == "regrade"
    messages, calls = ([], []) if regrade else conversation(path)
    # Apply the same credential guard as artifact import to selected conversation content.
    content = json.dumps([messages, calls])
    for name in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_SESSION_TOKEN"):
        if os.environ.get(name) and os.environ[name] in content:
            raise ValueError(f"Credential found in conversation at {path}; not uploading")
    start = nanoseconds(result.get("started_at") or result["finished_at"])
    end = nanoseconds(result["finished_at"])
    status = "ERROR" if result.get("exception_info") else "OK"
    outputs = {"outcome": record["tags"]["harbor.outcome"], "metrics": record["metrics"]}
    root = client.start_trace(
        name=f"{record['params']['kind']}: {result['task_name']}", span_type="CHAIN",
        experiment_id=experiment_id, run_id=run_id, start_time_ns=start,
        inputs={"task": result["task_name"], "messages": messages[:1]},
        tags={"harbor.imported": "true", "harbor.trial_id": record["tags"]["harbor.trial_id"],
              "harbor.kind": record["params"]["kind"], "harbor.outcome": outputs["outcome"]},
        attributes={"harbor.models": {k: v for k, v in record["params"].items()
                                      if k in {"model", "user_model"}}},
    )
    control_without_history = record["tags"].get("demo.kind") == "control" and not (messages or calls)
    if not regrade and not control_without_history and (result.get("agent_execution") or messages or calls):
        timing = result.get("agent_execution") or {}
        agent_start = nanoseconds(timing["started_at"]) if timing.get("started_at") else start
        agent_end = nanoseconds(timing["finished_at"]) if timing.get("finished_at") else end
        agent = client.start_span(
            "coding agent" if record.get("review") else "conversation",
            trace_id=root.trace_id, parent_id=root.span_id,
            span_type="AGENT", inputs={"messages": messages[:1]}, start_time_ns=agent_start,
        )
        for index, call in enumerate(calls):
            # Harbor exports call order but not per-tool start/end times. Zero-duration
            # markers avoid inventing latency or treating each message as an LLM call.
            tool = client.start_span(
                call["name"], trace_id=root.trace_id, parent_id=agent.span_id,
                span_type="TOOL", inputs=call["inputs"], start_time_ns=agent_start,
                attributes={"harbor.call_index": index, "harbor.timing": "unavailable"},
            )
            client.end_span(root.trace_id, tool.span_id, outputs=call["outputs"],
                            end_time_ns=agent_start)
        client.end_span(root.trace_id, agent.span_id, outputs={"messages": messages},
                        end_time_ns=agent_end)
    user_path = path / "user-agent/trajectory.json"
    if not regrade and record.get("review") and user_path.exists():
        user_data = json.loads(user_path.read_text())
        user_messages = [{"source": step.get("source"), "message": step.get("message")}
                         for step in user_data.get("steps", []) if step.get("message")]
        user = client.start_span(
            "synthetic user", trace_id=root.trace_id, parent_id=root.span_id,
            span_type="AGENT", inputs={"model": record["params"].get("user_model")},
            start_time_ns=start, attributes={"role": "synthetic_user",
                                            "harbor.timing": "trial envelope"},
        )
        for index, call in enumerate(trajectory_tools(user_data)):
            tool = client.start_span(
                call["name"], trace_id=root.trace_id, parent_id=user.span_id,
                span_type="TOOL", inputs=call["inputs"], start_time_ns=start,
                attributes={"role": "synthetic_user", "harbor.call_index": index,
                            "harbor.timing": "unavailable"},
            )
            client.end_span(root.trace_id, tool.span_id, outputs=call["outputs"], end_time_ns=start)
        client.end_span(root.trace_id, user.span_id, outputs={"messages": user_messages},
                        end_time_ns=end)
    if record.get("review"):
        review = client.start_span(
            "review (post-hoc)", trace_id=root.trace_id, parent_id=root.span_id,
            span_type="EVALUATOR", inputs={"scope": "task check and trial analysis"},
            start_time_ns=end,
            attributes={"harbor.timing": "marker only; not original execution latency"},
        )
        client.end_span(root.trace_id, review.span_id, outputs=record["review"], end_time_ns=end)
    timing = result.get("verifier") or {}
    if timing or result.get("verifier_result"):
        verifier = client.start_span(
            "verifier", trace_id=root.trace_id, parent_id=root.span_id, span_type="EVALUATOR",
            inputs={"task": result["task_name"]},
            start_time_ns=nanoseconds(timing["started_at"]) if timing.get("started_at") else end,
        )
        client.end_span(root.trace_id, verifier.span_id, outputs=outputs,
                        end_time_ns=nanoseconds(timing["finished_at"])
                        if timing.get("finished_at") else end)
    client.end_trace(root.trace_id, outputs=outputs, status=status, end_time_ns=end)
    return root.trace_id
