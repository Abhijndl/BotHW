#!/usr/bin/env python3
"""Whiff Culture: what a FlexyPe checkout holds for the bottles whose link failed, and a few others. Ids masked."""
import json, re, time, urllib.request, urllib.error

SITE = "https://www.whiffculture.com"
SHOP = "https://0dzeak-1m.myshopify.com"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36")


def call(url, body=None):
    req = urllib.request.Request(url, data=None if body is None else json.dumps(body).encode(),
                                 headers={"User-Agent": UA, "Accept": "application/json",
                                          "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")


def js(t):
    try:
        return json.loads(t)
    except ValueError:
        return {}


prods = []
for page in (1, 2):
    prods += js(call(f"{SHOP}/collections/testers/products.json?limit=250&page={page}")[1])["products"]
stock = [(p, [v for v in p["variants"] if v["available"]]) for p in prods]
stock = [(p, vs) for p, vs in stock if vs]
jpg = [x for x in stock if re.search(r"scandal|1.million.royal|club-black", x[0]["handle"])]
rest = sorted((x for x in stock if x not in jpg), key=lambda x: float(x[1][0]["price"]))
pick = jpg[:6] + [rest[0], rest[len(rest) // 3], rest[2 * len(rest) // 3], rest[-1]]
print(len(stock), "testers in stock; trying", len(pick))
for p, vs in pick:
    v = vs[0]
    print(f"\n{p['title']} | {p['handle']} | variant {v['id']} {v['title']!r} Rs {v['price']} | "
          f"{len(p['variants'])} variants, {len(vs)} in stock")
    item = {"slug": p["handle"], "name": p["title"].strip(), "size": v["title"], "price": float(v["price"]),
            "quantity": 1, "shopifyVariantId": f"gid://shopify/ProductVariant/{v['id']}"}
    code, body = call(f"{SITE}/api/checkout", {"items": [item], "returnUrl": f"{SITE}/cart"})
    d = js(body)
    sid = str(d.get("sessionId") or "")
    if not sid:
        print("   made:", code, body[:300])
        continue
    for wait in (0, 3):
        time.sleep(wait)
        code, body = call(f"https://api.flexype.in/v1/public/session/{sid}?source=CHECKOUT")
        s = js(body).get("data") or {}
        print(f"   read after {wait} s: {code}, items {len(s.get('items') or [])}, total {(s.get('pricing') or {}).get('total_payable')}")
        for it in s.get("items") or []:
            print("     -", {k: it.get(k) for k in ("title", "handle", "variant_id", "quantity", "item_price",
                                                     "total_price", "out_of_stock", "source")})
        if code != 200 or not s:
            print("     ", body.replace(sid, "<sid>")[:300])
    time.sleep(1.5)
