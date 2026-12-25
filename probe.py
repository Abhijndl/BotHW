#!/usr/bin/env python3
"""Scentira: is there a clearance collection under a new handle?"""
import json, time, urllib.request, urllib.error
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"
def get(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=25) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, ""
S = "https://www.scentira.in"
for page in (1, 2):
    c, b = get(f"{S}/collections.json?limit=250&page={page}")
    print("collections page", page, c)
    if c != 200: break
    for x in json.loads(b).get("collections", []):
        print(f"  {x['handle']}  ({x.get('products_count')}) {x['title']}")
    time.sleep(1)
for h in ("clearance", "clearance-sale", "sale", "new-offers"):
    c, b = get(f"{S}/collections/{h}/products.json?limit=5")
    print(h, c, len(json.loads(b).get("products", [])) if c == 200 else "")
    time.sleep(1)
