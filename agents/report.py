# agents/report.py
from __future__ import annotations
from agents.common import to_dict

def run(state):
    s = to_dict(state)
    # You may also render a narrative string here if desired
    s["report"] = {"url": "/report", "pdf_url": None}
    print("[report] report=", s["report"])
    return s