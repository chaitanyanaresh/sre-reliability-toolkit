import json
import re
from pathlib import Path

from dashboard.export_demo import export

ROOT = Path(__file__).resolve().parent.parent


def test_static_export_contains_generated_data(tmp_path):
    for directory in ("dashboard/static", "dashboard/data", "docs"):
        (tmp_path / directory).mkdir(parents=True)
    for path in ("dashboard/static/index.html", "dashboard/data/summary.json", "dashboard/data/series.json"):
        (tmp_path / path).write_bytes((ROOT / path).read_bytes())
    output = export(tmp_path).read_text(encoding="utf-8")
    payload = re.search(r'<script id="demo-data" type="application/json">(.*?)</script>', output).group(1)
    summary, series = json.loads(payload)
    assert summary == json.loads((ROOT / "dashboard/data/summary.json").read_text())
    assert series == json.loads((ROOT / "dashboard/data/series.json").read_text())
    assert "Independent portfolio" in output
    assert 'id="gate-result"' in output
    assert "not live monitoring" in output
    assert 'id="start-here"' in output
    assert 'id="plain-rates"' in output
    assert "not necessarily one person or one completed order" in output
    assert "Would you let this update reach shoppers?" in output
