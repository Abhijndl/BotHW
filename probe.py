#!/usr/bin/env python3
"""Probe #111: are Sovereign Scents partials and Acordell partials/decants really empty?"""
import json, time
from curl_cffi import requests as cr

S = cr.Session(impersonate="chrome124")


def log(*a):
    print(f"[{time.strftime('%H:%M:%S', time.gmtime(time.time() + 19800))} IST]", *a, flush=True)


def get(u):
    try:
        r = S.get(u, timeout=30)
        return r.status_code, r.text
    except Exception as e:
        return None, str(e)


for u in ("https://www.sovereignscents.in/api/products?partials=only&limit=1000&page=1",
          "https://www.sovereignscents.in/api/products?limit=50&page=1"):
    c, b = get(u)
    log("[SOV]", u, c, len(b))
    try:
        d = json.loads(b)
        ps = d.get("products") or []
        log("  keys", list(d)[:8], "products", len(ps), "instock", sum(1 for p in ps if p.get("inStock")))
        for p in ps[:5]:
            log("   ", p.get("name"), p.get("inStock"), p.get("category"), list(p)[:20])
    except Exception:
        log("  not json:", b[:300])
c, b = get("https://www.sovereignscents.in/shop?collection=partials")
log("[SOV page]", c, len(b), "partial" in b.lower())

for t in ("partial", "decant", "sample"):
    u = f"https://acordell.com/wp-json/wc/store/v1/products?per_page=100&page=1&search={t}"
    c, b = get(u)
    log("[ACO]", t, c, len(b))
    try:
        d = json.loads(b)
        log("  n", len(d), [(p.get("name"), p.get("is_in_stock")) for p in d[:8]])
    except Exception:
        log("  not json:", b[:300])
c, b = get("https://acordell.com/wp-json/wc/store/v1/products?per_page=20")
log("[ACO all]", c, len(b), b[:400])
