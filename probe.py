#!/usr/bin/env python3
"""Whiff: what does perfume.py's own reader see right now?"""
import json, time, urllib.request
import perfume_main as P
for w in P.WATCHES:
    if not w["id"].startswith("whiff"):
        continue
    prods, why = P.fetch_live(w)
    if prods is None:
        print(w["id"], "live failed", why); continue
    rs = P.rows_of(w, prods)
    av = [k for k, (p, vs) in rs.items() if P.available(vs)]
    print(w["id"], "bot live read:", len(rs), "rows,", len(av), "available", av[:5])
    for hdr in ({}, {"Accept-Language": "en-IN,en;q=0.9"}, {"Accept": "application/json"}):
        req = urllib.request.Request(f"{w['live']}/products.json?limit=250&page=1&_={int(time.time()*1000)}",
                                     headers={"User-Agent": P.UA, **hdr})
        with urllib.request.urlopen(req, timeout=20) as r:
            ps = json.loads(r.read())["products"]
        print("   headers", hdr, "available", sum(1 for p in ps if any(v.get("available") for v in p["variants"])))
        time.sleep(1)
    page, why = P.fetch_next(w)
    if page is not None:
        print("   page read:", len(page), "available", sum(1 for p in page if P.available(p["variants"])))
    else:
        print("   page failed", why)
    time.sleep(2)
