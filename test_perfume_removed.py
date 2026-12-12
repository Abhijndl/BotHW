#!/usr/bin/env python3
"""Abhi asked (12 Dec) to stop watching Acordell and Sniff: no list, no sale check for either."""
import importlib.util, os, sys

os.environ.pop("PERFUME_WATCHES", None)
SRC = sys.argv[1] if len(sys.argv) > 1 else "/home/claude/bothw/perfume.py"
spec = importlib.util.spec_from_file_location("perfume_under_test", SRC)
pf = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pf)

sites = " ".join(w["site"] + " " + w["store"] + " " + w["id"] for w in pf.WATCHES).lower()
for gone in ("acordell", "sniff"):
    assert gone not in sites, f"{gone} is still watched"
assert any(w["id"] == "whiff-partials" for w in pf.WATCHES)
assert len({w["id"] for w in pf.WATCHES}) == len(pf.WATCHES)
print("ok: Acordell and Sniff are not watched")
