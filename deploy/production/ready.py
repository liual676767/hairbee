"""Check all dependencies, including Redis even when the API returns HTTP 200 degraded."""
import json
import os
import urllib.request


def validate(ready, meta, revision):
    if ready.get("status") != "ok" or not all(
        ready["checks"][k]["ok"] is True for k in ("pgvector", "database", "redis")
    ):
        raise RuntimeError("Dependency not healthy")
    config = meta["data"]
    if (config["mode"], config["app_env"], config["version"]) != ("production", "production", revision):
        raise RuntimeError("Unexpected release or demo mode")


def read(path):
    with urllib.request.urlopen("http://127.0.0.1:8000" + path, timeout=8) as response:
        return json.load(response)


if __name__ == "__main__":
    validate(read("/health/ready"), read("/api/v1/meta/config"), os.environ["APP_VERSION"])
