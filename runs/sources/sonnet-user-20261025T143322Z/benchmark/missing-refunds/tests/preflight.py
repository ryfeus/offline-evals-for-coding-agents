import json
from pathlib import Path

import requests

try:
    for service in ("orders", "refunds"):
        response = requests.get(f"http://{service}:8000/health", timeout=5)
        response.raise_for_status()
except Exception as error:
    Path("/logs/verifier/error.json").write_text(
        json.dumps({"status": "infrastructure_error", "detail": str(error)})
    )
    raise
