#!/usr/bin/env python3
"""Probe #112: Sovereign Scents - which products are partials, and which API filter returns them?"""
import json, time
from curl_cffi import requests as cr

S = cr.Session(impersonate="chrome124")
B = "https://www.sovereignscents.in"


def log(*a):
    print(f"[{time.strftime('%H:%M:%S', time.gmtime(time.time() + 19800))} IST]", *a, flush=True)


allp, page = [], 1
while page <= 20:
    d = S.get(f"{B}/api/products?limit=1000&page={page}", timeout=30).json()
    allp += d.get("products") or []
    log("page", page, len(d.get("products") or []), d.get("pagination"))
    if not (d.get("pagination") or {}).get("hasMore"):
        break
    page += 1
parts = [p for p in allp if p.get("isPartial")]
log("all", len(allp), "isPartial", len(parts), "isPartial+inStock", sum(1 for p in parts if p.get("inStock")))
for p in parts[:8]:
    log("  ", p.get("name"), p.get("brand"), p.get("inStock"), p.get("manuallyDisabled"), p.get("category"), p.get("sizes"))
for q in ("partials=only", "partials=true", "isPartial=true", "partial=true", "collection=partials", "type=partials", "partials=1"):
    try:
        d = S.get(f"{B}/api/products?{q}&limit=1000&page=1", timeout=30).json()
        ps = d.get("products") or []
        log("[Q]", q, len(ps), "partial", sum(1 for p in ps if p.get("isPartial")))
    except Exception as e:
        log("[Q]", q, "err", e)
