#!/usr/bin/env python3
"""A deleted Shopify collection reads as gone (404), not as an empty list (22 Dec: Scentira clearance)."""
import importlib.util, json, os, sys

os.environ["FLEXY_API"] = "http://127.0.0.1:9"      # never the real one

PATH = sys.argv[1] if len(sys.argv) > 1 else "/home/claude/bothw/perfume.py"
os.environ.pop("PERFUME_WATCHES", None)
spec = importlib.util.spec_from_file_location("pf", PATH)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

w = m.W("t-gone", "Shop", "https://shop.test", "clearance", "clearance", "NEW", 30)
asked = []


def fake(exists, prods):
    def get(url, *a, **k):
        asked.append(url)
        if "/products.json" in url:
            return 200, json.dumps({"products": prods})
        if url.split("?")[0].endswith("/collections/clearance.json"):
            return (200, json.dumps({"collection": {"handle": "clearance"}})) if exists else (404, "")
        return 404, ""
    return get


one = [{"id": 1, "title": "A", "variants": [{"id": 11, "available": True, "price": "10"}]}]
fails = 0
m.get = fake(False, [])
got = m.fetch(w)
if got != (None, "HTTP 404"):
    print("FAIL deleted collection should read as HTTP 404:", got); fails += 1
m.get = fake(True, [])
if m.fetch(w) != ([], ""):
    print("FAIL an existing empty collection is just empty"); fails += 1
asked.clear()
m.get = fake(False, one)
got = m.fetch(w)
if got[0] is None or len(got[0]) != 1 or any("clearance.json" in u for u in asked):
    print("FAIL a non-empty read needs no extra check", got, asked); fails += 1

print("ok: deleted collection reads as 404; empty and full reads unchanged" if not fails else f"{fails} FAIL")
sys.exit(1 if fails else 0)
