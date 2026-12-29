#!/usr/bin/env python3
"""Abhi asked (12 Dec) to stop watching Acordell and Sniff: no list, no sale check for either.
29 Dec: Scentira clearance dropped too (its page 404 since 22 Dec); Scentira's other lists stay."""
import importlib.util, os, sys

os.environ["FLEXY_API"] = "http://127.0.0.1:9"      # never the real one

os.environ.pop("PERFUME_WATCHES", None)
SRC = sys.argv[1] if len(sys.argv) > 1 else "/home/claude/bothw/perfume.py"
spec = importlib.util.spec_from_file_location("perfume_under_test", SRC)
pf = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pf)

sites = " ".join(w["site"] + " " + w["store"] + " " + w["id"] for w in pf.WATCHES).lower()
for gone in ("acordell", "sniff"):
    assert gone not in sites, f"{gone} is still watched"
ids = {w["id"] for w in pf.WATCHES}
assert "scentira-clearance" not in ids, "Scentira clearance is still watched"
assert {"scentira-partials", "scentira-offers", "whiff-partials"} <= ids
assert len({w["id"] for w in pf.WATCHES}) == len(pf.WATCHES)
print("ok: Acordell, Sniff and Scentira clearance are not watched")
