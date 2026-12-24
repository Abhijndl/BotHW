#!/usr/bin/env python3
"""Whiff Culture: how the site's checkout answers for sold-out bottles, next to ones in stock. Ids masked."""
import json, re, time, urllib.request, urllib.error

SITE = "https://www.whiffculture.com"
SHOP = "https://0dzeak-1m.myshopify.com"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36")


def call(url, body=None):
    req = urllib.request.Request(url, data=None if body is None else json.dumps(body).encode(),
                                 headers={"User-Agent": UA, "Accept": "application/json",
                                          "Content-Type": "application/json"})
    t = time.time()
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            return r.status, r.read().decode("utf-8", "replace"), time.time() - t
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace"), time.time() - t


for coll in ("partial-sale", "testers", "flash-sale"):
    prods = json.loads(call(f"{SHOP}/collections/{coll}/products.json?limit=250&_={int(time.time())}")[1])["products"]
    prods.sort(key=lambda p: p["updated_at"], reverse=True)
    out = [p for p in prods if not any(v["available"] for v in p["variants"])]
    inn = [p for p in prods if any(v["available"] for v in p["variants"])]
    print(f"\n{coll}: {len(prods)} listed, {len(inn)} in stock")
    for tag, ps in (("SOLD OUT", out[:3] + out[-1:]), ("in stock", inn[:1])):
        for p in ps:
            v = next((v for v in p["variants"] if v["available"]), p["variants"][0])
            item = {"slug": p["handle"], "name": p["title"].strip(), "size": v["title"], "price": float(v["price"]),
                    "quantity": 1, "shopifyVariantId": f"gid://shopify/ProductVariant/{v['id']}"}
            code, body, took = call(f"{SITE}/api/checkout", {"items": [item], "returnUrl": f"{SITE}/cart"})
            print(f"  {tag} {p['title']} (changed {p['updated_at'][5:16]}): {code} in {took:.1f} s",
                  re.sub(r"[0-9a-f]{8}-[0-9a-f-]{27}", "<sid>", body)[:420])
            time.sleep(1.5)
