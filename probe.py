#!/usr/bin/env python3
"""Whiff testers: does live stock flap between reads? 15 reads, 10 s apart."""
import json, time, urllib.request

SHOP = "https://0dzeak-1m.myshopify.com/collections/testers/products.json?limit=250&page=1"
WATCH = ["mercedes-benz-club-black-edt-tester", "mercedes-benz-club-black-edp-tester",
         "bvlgari-man-glacial-essence-edp-tester", "nautica-voyage-tester", "burberry-london-for-him-edt-tester"]
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"
prev, flips = None, []
for i in range(15):
    try:
        req = urllib.request.Request(f"{SHOP}&_={int(time.time()*1000)}", headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=15) as r:
            h = {k: r.headers.get(k) for k in ("x-cache", "age", "cf-cache-status")}
            ps = json.loads(r.read())["products"]
    except Exception as e:
        print(i, "error", repr(e)); time.sleep(10); continue
    cur = {p["handle"]: any(v.get("available") for v in p["variants"]) for p in ps}
    print(i, time.strftime("%H:%M:%S"), len(cur), sum(cur.values()), h)
    if i == 0:
        for p in ps:
            if p["handle"] in WATCH:
                print("  ", p["handle"], "upd", p.get("updated_at"), "pub", p.get("published_at"),
                      [(v.get("available"), v.get("updated_at")) for v in p["variants"]])
    if prev is not None:
        for k in set(cur) | set(prev):
            if cur.get(k) != prev.get(k):
                flips.append((i, k, prev.get(k), cur.get(k)))
                print("   flip", k, prev.get(k), "->", cur.get(k))
    prev = cur
    time.sleep(10)
print("flips", len(flips))
