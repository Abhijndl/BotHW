#!/usr/bin/env python3
"""Probe #115: Sovereign Scents - how many products are isPartial, and which query returns them."""
import time
from curl_cffi import requests as cr


def log(*a):
    print(f"[{time.strftime('%H:%M:%S', time.gmtime(time.time() + 19800))} IST]", *a, flush=True)


S = "https://www.sovereignscents.in"
allp, page = [], 1
while page <= 10:
    d = cr.get(f"{S}/api/products?limit=1000&page={page}", impersonate="chrome124", timeout=30).json()
    allp += d.get("products") or []
    log("page", page, len(d.get("products") or []), d.get("pagination"))
    if not (d.get("pagination") or {}).get("hasMore"):
        break
    page += 1
part = [p for p in allp if p.get("isPartial")]
log("total", len(allp), "isPartial", len(part), "in stock", sum(1 for p in part if p.get("inStock")))
for p in part[:6]:
    log("   ", str(p.get("name"))[:50], p.get("inStock"), p.get("manuallyDisabled"), [s.get("size") for s in p.get("sizes") or []][:4])
for q in ["isPartial=true", "partial=true", "partials=true", "partials=only&isPartial=true", "type=Partials"]:
    d = cr.get(f"{S}/api/products?{q}&limit=1000&page=1", impersonate="chrome124", timeout=30).json()
    ps = d.get("products") or []
    log(q, len(ps), "of which partial", sum(1 for p in ps if p.get("isPartial")))
