"""Validate source drafts without inserting into the published catalog."""
import argparse
import json
from datetime import date
from pathlib import Path
from urllib.parse import urlparse


def validate(rows):
    errors = []
    seen = set()
    for index, row in enumerate(rows, 1):
        try:
            if not all(isinstance(row.get(k), str) and row[k].strip()
                       for k in ("source", "name", "variant", "checked")):
                raise ValueError("missing field")
            url = urlparse(row["source"])
            if url.scheme != "https" or not url.hostname or url.username or not url.path.startswith("/products/"):
                raise ValueError("invalid source")
            date.fromisoformat(row["checked"])
            if row.get("status") != "draft":
                raise ValueError("only drafts allowed")
            key = (url.hostname, row["name"].strip().casefold())
            if key in seen:
                raise ValueError("duplicate name on source site")
            seen.add(key)
        except (ValueError, AttributeError, TypeError) as exc:
            errors.append({"row": index, "error": str(exc)})
    return errors


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("file", type=Path)
    data = json.loads(parser.parse_args().file.read_text(encoding="utf8"))
    errors = validate(data)
    print(json.dumps({"rows": len(data), "errors": errors}))
    raise SystemExit(bool(errors))
