#!/usr/bin/env python3
"""FlexyPe on Whiff's Shopify theme: make one Buy Now session, read it back. No order is placed."""
import json, re, time, urllib.request, urllib.error
S, SHOP, API = "https://www.whiffculture.com", "0dzeak-1m.myshopify.com", "https://api.flexype.in"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
mask = lambda s: re.sub(r"[A-Za-z0-9_-]{20,}", "…", s)


def req(u, data=None):
    h = {"User-Agent": UA, "Accept": "application/json"}
    if data is not None:
        h["Content-Type"] = "application/json"
        data = json.dumps(data).encode()
    t = time.time()
    try:
        with urllib.request.urlopen(urllib.request.Request(u, data=data, headers=h), timeout=20) as r:
            c, b = r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        c, b = e.code, e.read().decode("utf-8", "replace")
    except Exception as e:
        return type(e).__name__, "", 0
    return c, b, time.time() - t


def shape(d, n=0):
    if isinstance(d, dict):
        return {k: shape(v, n + 1) if n < 3 else "." for k, v in d.items()}
    if isinstance(d, list):
        return [shape(d[0], n + 1)] if d else []
    return type(d).__name__


js = urllib.request.urlopen(urllib.request.Request("https://static.flexype.in/scripts/flexype-v2.min.js",
                                                   headers={"User-Agent": UA}), timeout=20).read().decode()
i = js.find("metadata:fn(),country_code")
print("payload tail:", js[i:i + 700])
for m in list(re.finditer(r"FLEXYPE_SESSION_ID\b(?!_)", js))[1:6]:
    print("--- session id use:", js[max(0, m.start() - 250):m.end() + 250])

c, b, _ = req(f"https://{SHOP}/collections/partial-sale/products.json?limit=250")
ps = json.loads(b)["products"]
for what, want in (("in stock", True), ("sold out", False)):
    p = next(p for p in ps if len(p["variants"]) == 1 and p["variants"][0]["available"] is want)
    v = p["variants"][0]
    c, b, t = req(f"{S}/cart/add.js", {"items": [{"id": v["id"], "quantity": 1}]})
    print("==", what, p["title"], v["price"], "add.js", c, f"{t:.1f}s")
    items = json.loads(b).get("items") if c == 200 else [{"id": v["id"], "variant_id": v["id"], "quantity": 1, "product_id": p["id"]}]
    small = [{"variant_id": v["id"], "quantity": 1, "product_id": p["id"]}]
    for name, its in (("cart items", items), ("ids only", small)):
        body = {"shop_domain": SHOP, "redirect_url": f"{S}/products/{p['handle']}", "items": its,
                "attributes": {}, "note": "", "country_code": "IN"}
        c, b, t = req(f"{API}/v1/public/session", body)
        try:
            d = json.loads(b)
        except ValueError:
            d = None
        print("  POST", name, c, f"{t:.1f}s", json.dumps(shape(d))[:700] if c in (200, 201) else mask(b[:300]))
        data = (d or {}).get("data") if isinstance(d, dict) else None
        sid = data if isinstance(data, str) else next((data[k] for k in ("session_id", "sessionId", "id", "_id") if data.get(k)), None) if isinstance(data, dict) else None
        if sid:
            c, b, t = req(f"{API}/v1/public/session/{sid}?source=CHECKOUT")
            s = (json.loads(b).get("data") or {}) if c == 200 else {}
            print("  GET", c, f"{t:.1f}s keys", sorted(s)[:40], "pricing", s.get("pricing"),
                  "items", [(x.get("variant_id") == v["id"], str(x.get("variant_id")) == str(v["id"]), x.get("out_of_stock")) for x in s.get("items") or []])
        time.sleep(1)
