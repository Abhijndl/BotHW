#!/usr/bin/env python3
"""Whiff partials: Shopify publish/update times vs bot alert times (17 Dec); stock of 4 alerted items."""
import json, time, urllib.request
import perfume_main as P

UA = P.UA
SHOP = "https://0dzeak-1m.myshopify.com"


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.loads(r.read()), dict(r.headers)


handles = ["arabiyat-prestige-marwa-partial-1", "afnan-9pm-night-out-partial", "afnan-supremacy-collector-s-edition-partial",
           "rayhaan-nocturno-elixir-partial", "rayhaan-cedrus-blanc-partial", "rayhaan-aquatica-partial",
           "rayhaan-terra-partial", "mykonos-reflection-partial", "mykonos-conquer-partial", "rasasi-hawas-ice-partial"]
for h in handles:
    try:
        d, _ = get(f"{SHOP}/products/{h}.json")
        p = d["product"]
        print(h, "| created", p.get("created_at"), "| published", p.get("published_at"), "| updated", p.get("updated_at"),
              "| var upd", [v.get("updated_at") for v in p.get("variants", [])][:3])
    except Exception as e:
        print(h, "error", repr(e))
    time.sleep(1)

for i in range(4):
    try:
        u = f"{SHOP}/collections/partial-sale/products.json?limit=250&page=1&_={int(time.time() * 1000)}"
        t = time.time()
        d, hd = get(u)
        print("live read", round(time.time() - t, 2), "s", len(d.get("products", [])),
              {k: v for k, v in hd.items() if k.lower() in ("age", "cache-control", "x-cache", "cf-cache-status", "date")})
    except Exception as e:
        print("live error", repr(e))
    time.sleep(2)

want = {"fheaven-minis": ["8393570287934", "12141084967230"], "scentira-offers": ["7260744646734"], "splash-minis": ["193680"]}
for w in P.WATCHES:
    if w["id"] not in want:
        continue
    rows, why = P.fetch(w)
    if rows is None:
        print(w["id"], "read failed", why)
        continue
    for p in rows:
        if str(p.get("id")) in want[w["id"]] or str(p.get("handle")) in want[w["id"]]:
            vs = p.get("variants") or []
            print(w["id"], p.get("title"), "| available now:", P.available(vs), "| price", P.low_price(vs))
    print(w["id"], "rows", len(rows), "ids found", [k for k in want[w["id"]] if any(str(p.get("id")) == k for p in rows)])
