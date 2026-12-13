#!/usr/bin/env python3
"""Probe #114: Sovereign Scents partials (bot reads 0) and Karz & Dolls reachability."""
import time, json
from curl_cffi import requests as cr


def log(*a):
    print(f"[{time.strftime('%H:%M:%S', time.gmtime(time.time() + 19800))} IST]", *a, flush=True)


S = "https://www.sovereignscents.in"
for q in ["partials=only", "", "collection=partials", "category=partials"]:
    u = f"{S}/api/products?{q}&limit=1000&page=1"
    try:
        r = cr.get(u, impersonate="chrome124", timeout=25)
        try:
            d = r.json()
        except Exception:
            d = None
        ps = (d or {}).get("products") if isinstance(d, dict) else None
        log(q or "(none)", r.status_code, "products:", len(ps) if isinstance(ps, list) else None,
            "keys:", list(d.keys())[:8] if isinstance(d, dict) else r.text[:150].replace("\n", " "))
        if isinstance(ps, list):
            for p in ps[:4]:
                log("   ", str(p.get("name"))[:50], "inStock", p.get("inStock"), "partial?",
                    {k: p.get(k) for k in p if "partial" in k.lower() or k in ("category", "collection", "type")})
    except Exception as e:
        log(q, "FAIL", repr(e)[:200])
try:
    r = cr.get(f"{S}/shop?collection=partials", impersonate="chrome124", timeout=25)
    log("shop page", r.status_code, len(r.text), "partial" in r.text.lower())
except Exception as e:
    log("shop page FAIL", repr(e)[:200])
for u in ["https://www.karzanddolls.com", "https://www.karzanddolls.com/details/hot-wheels/mainlines"]:
    t = time.time()
    try:
        r = cr.get(u, impersonate="chrome124", timeout=30)
        log("KND", u[-30:], r.status_code, len(r.text), f"{time.time() - t:.1f}s")
    except Exception as e:
        log("KND", u[-30:], "FAIL", type(e).__name__, f"{time.time() - t:.1f}s")
