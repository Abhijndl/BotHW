#!/usr/bin/env python3
"""Sovereign Scents: does partials=only still filter partials, or are partials elsewhere?"""
import json, time, urllib.request, collections

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"
B = "https://www.sovereignscents.in"


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.loads(r.read())


allp = []
for page in (1, 2):
    allp += get(f"{B}/api/products?limit=1000&page={page}").get("products") or []
print("all", len(allp))
print("keys", sorted(allp[0].keys()))
part = [p for p in allp if "partial" in json.dumps(p).lower()]
print("mention partial", len(part))
for p in part[:8]:
    print("  ", p.get("name"), "| inStock", p.get("inStock"), "|", {k: v for k, v in p.items() if "partial" in json.dumps(v).lower() or "partial" in k.lower()})
for k in ("category", "type", "collection", "collections", "tags", "productType", "isPartial", "partial"):
    vals = collections.Counter(json.dumps(p.get(k))[:60] for p in allp if k in p)
    if vals:
        print("field", k, vals.most_common(12))
for q in ("partials=true", "partials=1", "isPartial=true", "category=partials", "type=partial", "partial=true", "collection=partial"):
    try:
        d = get(f"{B}/api/products?{q}&limit=1000&page=1")
        print(q, (d.get("pagination") or {}).get("totalCount"))
    except Exception as e:
        print(q, "error", repr(e))
try:
    req = urllib.request.Request(f"{B}/shop?collection=partials", headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=25) as r:
        h = r.read().decode("utf-8", "replace")
    import re
    print("shop page", len(h), sorted(set(re.findall(r"/api/[A-Za-z0-9_/?=&.-]{0,80}", h)))[:20])
    print("partial mentions", len(re.findall(r"(?i)partial", h)), re.findall(r"(?i).{60}partial.{60}", h)[:5])
except Exception as e:
    print("shop page error", repr(e))
