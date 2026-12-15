#!/usr/bin/env python3
"""Probe: Karz & Dolls - find new homes of 404 shelves (pre-order-minigt, majorette/premium-cars, majorette/basic-cars)."""
import re, time
from curl_cffi import requests as cr


def log(*a):
    print(f"[{time.strftime('%H:%M:%S', time.gmtime(time.time() + 19800))} IST]", *a, flush=True)


K = "https://www.karzanddolls.com"
for p in ["/pre-orders/pre-order-minigt", "/majorette/premium-cars", "/majorette/basic-cars", "/majorette/majorette",
          "/pre-orders/pre-order-special-stock", "/mini-gt/mini-gt"]:
    try:
        r = cr.get(K + p, impersonate="chrome124", timeout=25, allow_redirects=True)
        log(p, r.status_code, len(r.text), r.url)
    except Exception as e:
        log(p, "ERR", type(e).__name__)
r = cr.get(K + "/", impersonate="chrome124", timeout=25)
links = sorted(set(re.findall(r'href="(?:https://www\.karzanddolls\.com)?(/[a-z0-9-]+/[a-z0-9-]+)/?"', r.text)))
log("home", r.status_code, len(links), "two-level links")
for l in links:
    if any(w in l for w in ("pre", "majorette", "mini", "order", "special")):
        log("  ", l)
log("all:", " ".join(links)[:3000])
for p in sorted({l for l in links if "pre" in l or "majorette" in l}):
    try:
        r2 = cr.get(K + p, impersonate="chrome124", timeout=25)
        log("try", p, r2.status_code, len(r2.text), r2.text.count("product-detail") or r2.text.count("/product/"))
    except Exception as e:
        log("try", p, "ERR", type(e).__name__)
