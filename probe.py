#!/usr/bin/env python3
"""Whiff partials wave of 17 Dec 02:01-02:06 UTC: Shopify updated_at vs bot detection; sovereign partials API."""
import json, time, urllib.request

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"
WAVE = ["MARWA", "9PM NIGHT OUT", "SUPREMACY COLLECTOR", "NOCTURNO ELIXIR", "CEDRUS BLANC", "AQUATICA",
        "TERRA", "REFLECTION", "CONQUER", "HAWAS ICE", "VANTAGE"]


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.status, {k: r.headers.get(k) for k in ("age", "x-cache", "cf-cache-status", "date")}, r.read()


try:
    c, h, b = get(f"https://0dzeak-1m.myshopify.com/collections/partial-sale/products.json?limit=250&_={int(time.time()*1000)}")
    ps = json.loads(b)["products"]
    print("whiff partial-sale", c, h, len(ps))
    for p in ps:
        if any(w.lower() in p["title"].lower() for w in WAVE):
            print(" ", p["title"][:45], "| pub", p.get("published_at"), "| upd", p.get("updated_at"),
                  "|", [(v.get("available"), v.get("updated_at")) for v in p["variants"]])
except Exception as e:
    print("whiff error", repr(e))

for q in ("partials=only", "collection=partials", ""):
    try:
        c, h, b = get(f"https://www.sovereignscents.in/api/products?{q}&limit=1000&page=1")
        d = json.loads(b)
        ps = d.get("products") if isinstance(d, dict) else None
        print("sovereign", repr(q), c, "keys", list(d)[:8] if isinstance(d, dict) else type(d),
              "n", len(ps) if isinstance(ps, list) else None, "pagination", d.get("pagination") if isinstance(d, dict) else None)
        if isinstance(ps, list):
            for p in ps[:5]:
                print("   ", p.get("name"), p.get("inStock"), p.get("category") or p.get("collection") or p.get("collections"))
    except Exception as e:
        print("sovereign", repr(q), "error", repr(e))
