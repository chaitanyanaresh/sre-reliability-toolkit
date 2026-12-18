"""Export a standalone, static demonstration from the generated dashboard data."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def export(root=ROOT):
    root = Path(root)
    template = (root / "dashboard/static/index.html").read_text(encoding="utf-8")
    data = [json.loads((root / "dashboard/data" / name).read_text(encoding="utf-8"))
            for name in ("summary.json", "series.json")]
    # Embedded data has no network dependency; escape HTML-significant characters.
    payload = json.dumps(data, ensure_ascii=True, separators=(",", ":")).replace("<", "\\u003c")
    marker = '<script>\n"use strict";'
    if template.count(marker) != 1:
        raise ValueError("dashboard template marker missing or ambiguous")
    result = template.replace(marker, '<script id="demo-data" type="application/json">' +
                              payload + '</script>\n' + marker)
    target = root / "docs/index.html"
    target.write_text(result, encoding="utf-8")
    return target


if __name__ == "__main__":
    print("Static snapshot exported:", export())
