"""Judge outages and unsupported evidence must not become successful scores."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import judge_explanation  # noqa: E402


def test_no_trajectory_is_skipped(tmp_path):
    judge_explanation.judge(tmp_path)
    result = json.loads((tmp_path / "judge.json").read_text())
    assert result["status"] == "skipped"
    assert "score" not in result


@pytest.mark.parametrize("failure", ["access", "unsupported_evidence"])
def test_judge_failures_are_errors(tmp_path, monkeypatch, failure):
    (tmp_path / "agent").mkdir()
    (tmp_path / "agent/trajectory.json").write_text('{"steps": []}')

    class Client:
        def converse(self, **kwargs):
            if failure == "access":
                raise RuntimeError("Access denied")
            return {"output": {"message": {"content": [{"text": json.dumps({
                "score": 2, "rationale": "Looks good", "evidence": ["invented-event"]
            })}]}}}

    monkeypatch.setattr(judge_explanation.boto3, "client", lambda *args, **kwargs: Client())
    judge_explanation.judge(tmp_path)
    result = json.loads((tmp_path / "judge.json").read_text())
    assert result["status"] == "error"
    assert "score" not in result
