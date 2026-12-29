#!/usr/bin/env python3
"""Whiff: where did /api/checkout go? (404 since 27/28 Dec)"""
import json, re, time, urllib.request, urllib.error
S, SHOP = "https://www.whiffculture.com", "https://0dzeak-1m.myshopify.com"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
mask = lambda s: re.sub(r"[A-Za-z0-9_-]{20,}", "…", s)


def req(u, data=None, acc="*/*", hd=None, method=None):
    h = {"User-Agent": UA, "Accept": acc, **(hd or {})}
    if data is not None:
        h["Content-Type"] = "application/json"
        data = json.dumps(data).encode()
    try:
        with urllib.request.urlopen(urllib.request.Request(u, data=data, headers=h, method=method), timeout=20) as r:
            return r.status, dict(r.headers), r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read().decode("utf-8", "replace")
    except Exception as e:
        return type(e).__name__, {}, ""


c, h, b = req(S + "/", acc="text/html")
print("home", c, len(b), "powered", h.get("X-Powered-By"), "server", h.get("Server"), "shopid", h.get("X-ShopId"))
for k in ("Shopify.theme", "self.__next_f", "__NEXT_DATA__", "flexype", "FlexyPe", "flx", "cashfree", "razorpay", "gokwik", "shiprocket", "fastrr", "/api/checkout"):
    print("  home key", k, b.count(k))
for m in list(re.finditer(r"flexype|flx_|FlexyPe", b, re.I))[:6]:
    print("   ctx:", mask(b[max(0, m.start() - 150):m.end() + 150].replace("\n", " ")))
for s in sorted(set(re.findall(r'<script[^>]+src="([^"]+)"', b)))[:40]:
    print("  script", mask(s)[:160])

c, h, b = req(f"{SHOP}/collections/partial-sale/products.json?limit=250", acc="application/json")
ps = json.loads(b)["products"] if c == 200 else []
pick = next((p for p in ps if len(p["variants"]) == 1 and p["variants"][0].get("available")), None)
print("live partials", c, len(ps), "pick", pick and pick["handle"])
if pick:
    v = pick["variants"][0]
    c, h, b = req(f"{S}/products/{pick['handle']}", acc="text/html")
    print("product page", c, len(b))
    for k in ("flexype", "FlexyPe", "flx", "buy-now", "Buy Now", "Buy it now", "shopify-payment-button", "/cart/add", "checkout", "/api/"):
        print("  page key", k, b.count(k))
    for m in list(re.finditer(r"flexype|flx_s|buy.?now", b, re.I))[:10]:
        print("   ctx:", mask(b[max(0, m.start() - 200):m.end() + 200].replace("\n", " ")))
    item = {"slug": pick["handle"], "name": pick["title"], "size": v.get("title"), "price": float(v["price"]),
            "quantity": 1, "shopifyVariantId": f"gid://shopify/ProductVariant/{v['id']}"}
    for path in ("/api/checkout", "/api/checkout/", "/api/flexype/checkout", "/apps/flexype/checkout"):
        c, h, b = req(S + path, {"items": [item], "returnUrl": S + "/cart"}, acc="application/json")
        print("POST", path, c, h.get("Content-Type"), mask(b[:200].replace("\n", " ")))
        time.sleep(1)
    c, h, b = req(f"{S}/products/{pick['handle']}.js", acc="application/json")
    print("product .js on site", c, mask(b[:120]))

c, h, b = req(S + "/cart.js", acc="application/json")
print("GET /cart.js", c, mask(b[:150]))
c, h, b = req(f"{S}/collections/partial-bottles", acc="text/x-component", hd={"RSC": "1"})
print("RSC collection", c, h.get("Content-Type"), len(b), mask(b[:150].replace("\n", " ")))
c, h, b = req(f"{S}/collections/partial-bottles/products.json?limit=5", acc="application/json")
print("site partial-bottles products.json", c, mask(b[:150]))
c, h, b = req(f"{S}/collections/partial-sale/products.json?limit=5", acc="application/json")
print("site partial-sale products.json", c, mask(b[:150]))
