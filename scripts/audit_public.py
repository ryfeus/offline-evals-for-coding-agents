"""Validate the curated public evidence without Docker, credentials, or model calls."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from check import ROOT

PATTERNS = {
    "AWS access key": re.compile(rb"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"),
    "provider key": re.compile(rb"\bsk-(?:ant-|proj-)?[A-Za-z0-9_-]{24,}"),
    "GitHub token": re.compile(rb"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[\w]{30,})"),
    "private key": re.compile(rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    "personal macOS path": re.compile(rb"/Users/[A-Za-z0-9_.@-]+/"),
    "personal Linux path": re.compile(rb"/home/(?!demo/|agent/|user/|sandbox/|runner/)[A-Za-z0-9_.@-]+/"),
    "personal Windows path": re.compile(rb"[A-Za-z]:\\Users\\[A-Za-z0-9_.@-]+\\"),
    "Slack token": re.compile(rb"\bxox[baprs]-[A-Za-z0-9-]{20,}"),
    "JWT": re.compile(rb"\beyJ[A-Za-z0-9_-]{12,}\.[A-Za-z0-9_-]{12,}\.[A-Za-z0-9_-]{12,}"),
    "AWS account ARN": re.compile(rb"arn:aws[^:]*:[^:]*:[^:]*:(?!000000000000)[0-9]{12}:"),
}
ENV_KEYS = {"AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_SESSION_TOKEN",
            "OPENAI_API_KEY", "ANTHROPIC_API_KEY", "CLAUDE_CODE_OAUTH_TOKEN",
            "AWS_BEARER_TOKEN_BEDROCK", "GITHUB_TOKEN", "GH_TOKEN", "HF_TOKEN"}
FORBIDDEN = {".git", ".env", ".acpxrc.json", ".claude.json", "auth.json", "settings.json"}


def check_env(value, path):
    if isinstance(value, dict):
        for key, item in value.items():
            if key in ENV_KEYS and item not in (None, "", "${" + key + "}"):
                raise ValueError(f"Non-placeholder credential field {key}: {path}")
            check_env(item, path)
    elif isinstance(value, list):
        for item in value:
            check_env(item, path)


def audit(root=ROOT):
    root = Path(root)
    manifest = json.loads((root / "runs/public-manifest.json").read_text())
    allowed_configs = set(manifest.get("allowed_task_configs", []))
    for relative, record in manifest["files"].items():
        path = root / relative
        if not path.is_file() or path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):
            raise ValueError(f"Missing or unsafe exported file: {relative}")
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != record["sha256"]:
            raise ValueError(f"Export checksum changed: {relative}")
    # Also reject unexpected files inside the curated directories.
    folders = [root / job["path"] for job in manifest["jobs"]]
    folders += [root / snapshot for snapshot in manifest["snapshots"]]
    folders += [root / p for p in manifest.get("additional_roots", [])]
    dynamic_reports = set()
    for folder in folders:
        for path in folder.rglob("*"):
            if path.is_symlink() or (str(path.relative_to(root)) not in allowed_configs
                                    and any(part in FORBIDDEN
                                            for part in path.relative_to(root).parts)):
                raise ValueError(f"Forbidden exported path: {path.relative_to(root)}")
            if path.is_file() and path.name == "analysis.json":
                dynamic_reports.add(str(path.relative_to(root)))
            if (path.is_file() and str(path.relative_to(root)) not in manifest["files"]
                    and path.name != "analysis.json"):
                raise ValueError(f"Unreviewed exported file: {path.relative_to(root)}")
    review_root = root / "reviews/demo"
    if review_root.exists():
        dynamic_reports.update(str(p.relative_to(root)) for p in review_root.rglob("*.json")
                               if "jobs" not in p.relative_to(review_root).parts)
    for relative in [*manifest["files"], "runs/public-manifest.json", *dynamic_reports]:
        path = root / relative
        data = path.read_bytes()
        for label, pattern in PATTERNS.items():
            if pattern.search(data):
                raise ValueError(f"{label} pattern: {relative}")
        if path.suffix == ".json":
            check_env(json.loads(data), relative)
        elif path.suffix == ".jsonl":
            for line in data.splitlines():
                if line.strip():
                    check_env(json.loads(line), relative)
    trials = [p for job in manifest["jobs"] for p in (root / job["path"]).glob("*/result.json")]
    if len(trials) != manifest["trial_count"]:
        raise ValueError("Curated trial count changed")
    ids = set()
    for path in trials:
        result = json.loads(path.read_text())
        if result["id"] in ids:
            raise ValueError(f"Duplicate trial ID: {path.relative_to(root)}")
        ids.add(result["id"])
        reward = result["verifier_result"]["rewards"]["reward"]
        if result.get("exception_info") or reward not in (0, 1):
            raise ValueError(f"Unexpected curated outcome: {path.relative_to(root)}")
        if float((path.parent / "verifier/reward.txt").read_text()) != reward:
            raise ValueError(f"Reward mismatch: {path.relative_to(root)}")
        source = result.get("config", {}).get("source_trial")
        if source and not (root / source["path"]).is_dir():
            raise ValueError(f"Missing regrade source: {path.relative_to(root)}")
    return {"jobs": len(manifest["jobs"]), "trials": len(trials), "files": len(manifest["files"])}


def check_content(data, relative):
    """Report only pattern and filename; never echo a suspected secret."""
    for label, pattern in PATTERNS.items():
        if pattern.search(data):
            raise ValueError(f"{label} pattern: {relative}")


def public_files(root):
    """Include tracked files even if ignored, plus files a normal git add would add."""
    root = Path(root).resolve()
    top = subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "--show-toplevel"], text=True).strip()
    if Path(top).resolve() != root:
        raise ValueError("Release audit must run at the repository root")
    names = subprocess.check_output([
        "git", "-C", str(root), "ls-files", "--cached", "--others", "--exclude-standard", "-z",
    ]).decode().split("\0")
    return sorted(set(filter(None, names)))


def audit_release(root=ROOT):
    """Scan the complete prospective Git release, including docs, scripts and configs."""
    root = Path(root)
    files = public_files(root)
    manifest = json.loads((root / "runs/public-manifest.json").read_text())
    allowed_configs = set(manifest.get("allowed_task_configs", []))
    private_dirs = {".git", ".aws", ".codex", ".claude", ".venv", ".mlflow", ".build",
                    "__pycache__", ".pytest_cache", ".ruff_cache", "node_modules"}
    total_bytes = 0
    for relative in files:
        path = root / relative
        parts = Path(relative).parts
        forbidden = (bool(private_dirs & set(parts)) or path.name.startswith(".env")
                     or path.suffix in {".pyc", ".db", ".sqlite", ".sqlite3", ".pem", ".key"}
                     or (path.name in FORBIDDEN and relative not in allowed_configs)
                     or relative.startswith("reviews/demo/jobs/"))
        if (forbidden or path.is_symlink() or not path.is_file()
                or not path.resolve().is_relative_to(root.resolve())):
            raise ValueError(f"Unsafe release file: {relative}")
        data = path.read_bytes()
        total_bytes += len(data)
        check_content(data, relative)
        if path.suffix in {".json", ".jsonl"}:
            records = ([json.loads(data)] if path.suffix == ".json" else
                       [json.loads(line) for line in data.splitlines() if line.strip()])
            for record in records:
                check_env(record, relative)
                # Decode JSON escapes before scanning paths and token values again.
                check_content(json.dumps(record, ensure_ascii=False).replace(
                    "\\\\", "\\").replace("\\/", "/").encode(), relative)
        elif path.suffix in {".yaml", ".yml"}:
            for key, value in re.findall(r"(?m)^\s*([A-Z_]+):\s*(.*?)\s*$", data.decode()):
                if key in ENV_KEYS:
                    value = value.strip("\"'")
                    check_env({key: value}, relative)
    missing = set(manifest["files"]) - set(files)
    if missing:
        raise ValueError(f"Exported evidence excluded from Git: {sorted(missing)[0]}")
    return {"files": len(files), "bytes": total_bytes,
            "scope": "tracked plus untracked, non-ignored files"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", action="store_true",
                        help="Also scan all prospective Git files; requires a Git checkout")
    args = parser.parse_args()
    result = audit()
    if args.release:
        result["release"] = audit_release()
    print(json.dumps(result, indent=2))
