#!/usr/bin/env python3
"""Sovereign Scents: how many partials exist, and which query the shop page uses."""
import json, re, urllib.request
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"
S = "https://www.sovereignscents.in"


def get(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=30) as r:
            return r.read()
    except Exception as e:
        print("ERR", u, repr(e)[:150])
        return b""


allp = []
for page in (1, 2, 3):
    d = json.loads(get(f"{S}/api/products?limit=1000&page={page}") or b"{}")
    allp += d.get("products") or []
    if not (d.get("pagination") or {}).get("hasMore"):
        break
print("total", len(allp))
par = [p for p in allp if p.get("isPartial")]
print("isPartial", len(par), "in stock", sum(1 for p in par if p.get("inStock") and not p.get("manuallyDisabled")))
for p in par[:8]:
    print(" ", p.get("brand"), "|", p.get("name"), p.get("inStock"), p.get("updatedAt"), p.get("sizes"))
print("names with 'partial'", sum(1 for p in allp if "partial" in str(p.get("name")).lower()))
print("types", sorted({str(p.get("type")) for p in allp}))
html = get(f"{S}/shop?collection=partials").decode("utf-8", "replace")
for js in sorted(set(re.findall(r"/_next/static/chunks/[A-Za-z0-9_/.-]+\.js", html))):
    t = get(S + js).decode("utf-8", "replace")
    for m in re.finditer(r"(?i)partial", t):
        print(js, t[max(0, m.start() - 120):m.end() + 120].replace("\n", " "))
        break
    for m in re.finditer(r"api/products[^\"'`]{0,120}", t):
        print(js, "API", t[max(0, m.start() - 80):m.end() + 60].replace("\n", " "))
