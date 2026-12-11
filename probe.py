#!/usr/bin/env python3
"""Probe: Acordell 403 since 10 Dec 23:56 UTC - who is blocking, and does a browser-like client get through?"""
import time, urllib.request, json
from curl_cffi import requests as cr

def log(*a):
    print(f"[{time.strftime('%H:%M:%S', time.gmtime(time.time() + 19800))} IST]", *a, flush=True)

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
URLS = ["https://acordell.com/wp-json/wc/store/v1/products?per_page=100&page=1&search=partial",
        "https://acordell.com/shop/", "https://acordell.com/", "https://acordell.com/robots.txt"]
for u in URLS:
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA, "Accept": "application/json,text/html"}), timeout=20)
        log("[urllib]", u, r.status, r.headers.get("server"), r.read(200)[:200])
    except urllib.error.HTTPError as e:
        log("[urllib]", u, e.code, dict(e.headers).get("Server") or dict(e.headers).get("server"), {k: v for k, v in e.headers.items() if k.lower().startswith(("cf-", "x-", "server"))}, e.read(300)[:300])
    except Exception as e:
        log("[urllib]", u, type(e).__name__, e)
S = cr.Session(impersonate="chrome124")
for u in URLS:
    try:
        r = S.get(u, timeout=25)
        log("[cffi]", u, r.status_code, r.headers.get("server"), {k: v for k, v in r.headers.items() if k.lower().startswith(("cf-", "x-"))}, r.text[:200].replace("\n", " "))
        if r.status_code == 200 and "wc/store" in u:
            d = r.json(); log("   products", len(d), [p.get("name") for p in d[:5]])
    except Exception as e:
        log("[cffi]", u, type(e).__name__, e)
