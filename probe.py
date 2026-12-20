#!/usr/bin/env python3
"""Whiff live store: publish/update times of yesterday's alerted partials (alert latency)."""
import json, urllib.request, time
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"
want = ["afnan-supremacy-incense-partial", "issey-miyake-leau-dissey-pour-homme-intense-partial", "khadlaj-muse-partial",
        "mykonos-glitch-partial", "mykonos-marbella-partial", "rayhaan-kiss-partial", "rayhaan-palawan-partial",
        "lattafa-khamrah-qahwa-partial", "lattafa-asad-bourbon-partial"]
out = []
for page in range(1, 8):
    req = urllib.request.Request(f"https://0dzeak-1m.myshopify.com/products.json?limit=250&page={page}&_={int(time.time()*1000)}", headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=20) as r:
        ps = json.loads(r.read())["products"]
    out += ps
    if len(ps) < 250:
        break
print("products", len(out))
for p in out:
    if p["handle"] in want:
        print(p["handle"], "created", p.get("created_at"), "published", p.get("published_at"), "updated", p.get("updated_at"),
              [(v.get("title"), v.get("available"), v.get("updated_at")) for v in p["variants"]])
