#!/usr/bin/env python3
"""Probe #113: Acordell — the perfume bot's own request (URLError reason) vs browser-like TLS."""
import time, sys, traceback
sys.path.insert(0, ".")
import perfume_main as pm
from curl_cffi import requests as cr


def log(*a):
    print(f"[{time.strftime('%H:%M:%S', time.gmtime(time.time() + 19800))} IST]", *a, flush=True)


U = "https://acordell.com/wp-json/wc/store/v1/products?per_page=5&search=decant"
for i in range(2):
    try:
        c, b = pm.get(U)
        log("bot get", c, b[:150])
    except Exception as e:
        log("bot get FAIL", repr(e)[:400], repr(getattr(e, "reason", ""))[:300])
for imp in ["chrome124", "safari17_0"]:
    try:
        r = cr.get(U, impersonate=imp, timeout=20)
        log("cffi", imp, r.status_code, r.headers.get("server"), r.text[:200])
    except Exception as e:
        log("cffi", imp, "FAIL", repr(e)[:300])
    try:
        r = cr.get("https://acordell.com/shop/", impersonate=imp, timeout=20)
        log("cffi shop", imp, r.status_code, r.headers.get("server"), r.text[:200].replace("\n", " "))
    except Exception as e:
        log("cffi shop", imp, "FAIL", repr(e)[:300])
log("done")
