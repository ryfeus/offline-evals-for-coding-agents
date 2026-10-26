"""Public export integrity and portable credential selection."""
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import audit_public  # noqa: E402
import simulate  # noqa: E402
import track_mlflow  # noqa: E402


@pytest.mark.parametrize("profile", [None, "demo-profile"])
def test_credentials_use_selected_profile_without_account_restriction(monkeypatch, profile):
    if profile:
        monkeypatch.setenv("AWS_PROFILE", profile)
    else:
        monkeypatch.delenv("AWS_PROFILE", raising=False)
    commands = []

    def export(command, **kwargs):
        commands.append(command)
        return json.dumps({"AccessKeyId": "example-access", "SecretAccessKey": "example-secret",
                           "SessionToken": "example-session"})

    monkeypatch.setattr(simulate.subprocess, "check_output", export)
    credentials = simulate.aws_credentials()
    assert commands == [["aws", "configure", "export-credentials", "--profile",
                         profile or "default", "--format", "process"]]
    assert credentials["AWS_SESSION_TOKEN"] == "example-session"
    assert credentials["AWS_REGION"] == "us-west-2"


def test_public_evidence_is_complete_and_sanitized():
    result = audit_public.audit()
    assert result["jobs"] == 10 and result["trials"] == 23


def test_manifest_assigns_series_only_to_curated_jobs(tmp_path, monkeypatch):
    monkeypatch.setattr(track_mlflow, "ROOT", tmp_path)
    (tmp_path / "runs").mkdir()
    (tmp_path / "runs/public-manifest.json").write_text(json.dumps({
        "series": [{"name": "demo-series", "jobs": ["curated-job"]}],
    }))
    result = {"task_name": "daily-breakdown", "id": "trial"}
    saved = track_mlflow.trial_record(tmp_path / "curated-job/trial", result)
    fresh = track_mlflow.trial_record(tmp_path / "new-job/trial", result)
    assert saved["tags"]["harbor.series"] == "demo-series"
    assert "harbor.series" not in fresh["tags"]


def test_credential_audit_rejects_literal_values_without_echoing_them():
    with pytest.raises(ValueError) as caught:
        audit_public.check_env({"env": {"AWS_SESSION_TOKEN": "example-private-value"}}, "sample")
    assert "example-private-value" not in str(caught.value)


def test_demo_selection_matches_historical_locks_and_sources():
    root = Path(__file__).resolve().parents[1]
    manifest = json.loads((root / "demo-manifest.json").read_text())
    rows = manifest["trials"]
    assert len({r["trial_id"] for r in rows}) == len(rows) == 27
    assert {kind: sum(r["kind"] == kind for r in rows)
            for kind in ("agent", "regrade", "control")} == {
                "agent": 15, "regrade": 3, "control": 9}
    assert len({r["viewer_job"] for r in rows}) == 12
    assert not {"sol-partial", "sonnet-missing"} & {r["key"] for r in rows}
    assert sum(r.get("comparison") == "daily-four-models" for r in rows) == 4
    for group in ("partial-four-models", "missing-four-models"):
        assert sum(r.get("comparison") == group for r in rows) == 4
    comparison = [r for r in rows if r.get("comparison")]
    assert len(comparison) == 12
    for job in {r["viewer_job"] for r in comparison}:
        assert {r["task_version"] for r in comparison if r["viewer_job"] == job} == {
            "daily-v1", "partial-refund", "missing-refunds"}

    for row in rows:
        trial = root / row["path"]
        result = json.loads((trial / "result.json").read_text())
        lock = json.loads((trial / "lock.json").read_text())
        task = manifest["task_versions"][row["task_version"]]
        assert lock["task"]["digest"] == task["lock_digest"]
        assert result["verifier_result"]["rewards"]["reward"] == row["functional_reward"]
        assert (trial / "artifacts/repo/report_app/report.py").exists()
        if row.get("source_path"):
            assert (root / row["source_path"] / "result.json").exists()
    assert set(manifest["published_benchmark_versions"].values()) <= {
        task["lock_digest"] for task in manifest["task_versions"].values()}


@pytest.mark.parametrize("name,content", [
    ("README.md", "/" + "Users/" + "private-person/project"),
    ("notes.md", "AS" + "IA" + "A" * 16),
    ("config.yaml", "env:\n  AWS_SESSION_TOKEN: private-test-value\n"),
    ("config.json", json.dumps({"AWS_BEARER_TOKEN_BEDROCK": "private-test-value"})),
    ("output.json", json.dumps({"path": "C:" + chr(92) + "Users" + chr(92)
                               + "private-person" + chr(92) + "file"})),
])
def test_release_audit_covers_files_outside_runs(tmp_path, monkeypatch, name, content):
    (tmp_path / "runs").mkdir()
    (tmp_path / "runs/public-manifest.json").write_text('{"files": {}}')
    (tmp_path / name).write_text(content)
    monkeypatch.setattr(audit_public, "public_files", lambda root: [name])
    with pytest.raises(ValueError) as error:
        audit_public.audit_release(tmp_path)
    assert name in str(error.value)
    assert "private-test-value" not in str(error.value)
    assert "private-person" not in str(error.value)


def test_release_audit_rejects_ignored_but_tracked_runtime_files(tmp_path, monkeypatch):
    (tmp_path / "runs").mkdir()
    (tmp_path / "runs/public-manifest.json").write_text('{"files": {}}')
    (tmp_path / ".mlflow").mkdir()
    (tmp_path / ".mlflow/tracking.db").write_bytes(b"local tracking state")
    monkeypatch.setattr(audit_public, "public_files", lambda root: [".mlflow/tracking.db"])
    with pytest.raises(ValueError, match="Unsafe release file"):
        audit_public.audit_release(tmp_path)


def test_release_audit_detects_evidence_omitted_by_gitignore(tmp_path, monkeypatch):
    (tmp_path / "runs").mkdir()
    (tmp_path / "runs/public-manifest.json").write_text(json.dumps({
        "files": {"runs/required.json": {"sha256": "unused"}},
    }))
    monkeypatch.setattr(audit_public, "public_files", lambda root: [])
    with pytest.raises(ValueError, match="Exported evidence excluded from Git"):
        audit_public.audit_release(tmp_path)


def test_release_audit_accepts_placeholders_and_demo_paths(tmp_path, monkeypatch):
    (tmp_path / "runs").mkdir()
    (tmp_path / "runs/public-manifest.json").write_text('{"files": {}}')
    (tmp_path / "config.yaml").write_text("env:\n  AWS_SESSION_TOKEN: ${AWS_SESSION_TOKEN}\n")
    (tmp_path / "result.json").write_text(json.dumps({"path": "/home/demo/project"}))
    monkeypatch.setattr(audit_public, "public_files", lambda root: ["config.yaml", "result.json"])
    assert audit_public.audit_release(tmp_path)["files"] == 2
