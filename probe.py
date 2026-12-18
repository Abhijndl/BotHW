#!/usr/bin/env python3
"""Whiff partials: are the 10 items updated at 07:52 IST today in stock?"""
import json, urllib.request
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"
S = "https://0dzeak-1m.myshopify.com"
hs = {"arabiyat-prestige-marwa-partial-1", "afnan-9pm-night-out-partial", "afnan-supremacy-collector-s-edition-partial",
      "rayhaan-nocturno-elixir-partial", "rayhaan-cedrus-blanc-partial", "rayhaan-aquatica-partial", "rayhaan-terra-partial",
      "mykonos-reflection-partial", "mykonos-conquer-partial", "rasasi-hawas-ice-partial"}
for h in sorted(hs):
    req = urllib.request.Request(f"{S}/products/{h}.js", headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=20) as r:
        p = json.loads(r.read())
    print(h, "available", p.get("available"), [(v.get("available"), v.get("price")) for v in p.get("variants", [])], "tags", p.get("tags"))
req = urllib.request.Request(f"{S}/collections/partial-sale/products.json?limit=250", headers={"User-Agent": UA})
with urllib.request.urlopen(req, timeout=20) as r:
    ps = json.loads(r.read())["products"]
print("collection", len(ps), "in stock", sum(any(v["available"] for v in p["variants"]) for p in ps),
      "updated today 07:5x", sum(p["updated_at"].startswith("2026-12-18T07:5") for p in ps))
