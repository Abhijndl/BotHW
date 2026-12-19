#!/usr/bin/env python3
"""Sovereign Scents: does the store still have partials, and which query lists them?"""
import json, urllib.request, collections
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"
def get(q):
    req = urllib.request.Request(f"https://www.sovereignscents.in/api/products?{q}", headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())
allp = []
for page in (1, 2, 3):
    d = get(f"limit=1000&page={page}")
    allp += d["products"]
    if not d["pagination"]["hasMore"]:
        break
print("all", len(allp))
part = [p for p in allp if p.get("isPartial")]
print("isPartial", len(part), "in stock", sum(1 for p in part if p.get("inStock") and not p.get("manuallyDisabled")))
print("types", collections.Counter(p.get("type") for p in allp).most_common(12))
print("categories", collections.Counter(p.get("category") for p in allp).most_common(12))
print("name has partial", sum(1 for p in allp if "partial" in (p.get("name") or "").lower()))
for p in sorted(part, key=lambda p: p.get("updatedAt") or "")[-8:]:
    print(" ", p.get("updatedAt"), p.get("createdAt"), p.get("brand"), "|", p.get("name"), p.get("inStock"), p.get("manuallyDisabled"), [s.get("size") for s in p.get("sizes") or []])
for q in ["partials=only", "partials=true", "isPartial=true", "partial=true", "collection=partials", "type=Partials", "partials=1", "filter=partials"]:
    try:
        d = get(q + "&limit=1000")
        ps = d.get("products") or []
        print("Q", q, len(ps), "partials among them", sum(1 for p in ps if p.get("isPartial")), d.get("pagination", {}).get("totalCount"))
    except Exception as e:
        print("Q", q, repr(e)[:100])
