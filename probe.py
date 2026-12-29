#!/usr/bin/env python3
"""Whiff on Shopify: FlexyPe SDK endpoints, and /cart/add.js as a stock check."""
import json, re, time, urllib.request, urllib.error
S, SHOP = "https://www.whiffculture.com", "https://0dzeak-1m.myshopify.com"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
mask = lambda s: re.sub(r"[A-Za-z0-9_-]{24,}", "…", s)


def req(u, data=None, acc="*/*", hd=None):
    h = {"User-Agent": UA, "Accept": acc, **(hd or {})}
    if data is not None:
        h["Content-Type"] = "application/json"
        data = json.dumps(data).encode()
    try:
        with urllib.request.urlopen(urllib.request.Request(u, data=data, headers=h), timeout=20) as r:
            return r.status, dict(r.headers), r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read().decode("utf-8", "replace")
    except Exception as e:
        return type(e).__name__, {}, ""


c, h, js = req("https://static.flexype.in/scripts/flexype-v2.min.js")
print("sdk", c, len(js))
for u in sorted(set(re.findall(r"https?://[a-zA-Z0-9.-]*flexype[a-zA-Z0-9./_-]*", js))):
    print("  url", u)
for p in sorted(set(re.findall(r"[\"'`](/[a-zA-Z0-9/_${}.-]{3,80})[\"'`]", js)))[:80]:
    print("  path", p)
for k in ("session", "checkout", "cart", "buynow", "createSession", "flx_s", "fetch(", "lines", "variant_id", "variantId", "cartToken"):
    print("  key", k, js.count(k))
for m in list(re.finditer(r"session", js))[:12]:
    print("   ctx:", js[max(0, m.start() - 160):m.end() + 160].replace("\n", " "))
c, h, b = req(S + "/products/rasasi-hawas-partial", acc="text/html")
i = b.find("FLEXY_OPTIONS")
print("inline sdk glue:", mask(b[i:i + 3000].replace("\n", " ")))

c, h, b = req(f"{SHOP}/collections/partial-sale/products.json?limit=250", acc="application/json")
ps = json.loads(b)["products"]
inn = next(p for p in ps if len(p["variants"]) == 1 and p["variants"][0]["available"])
out = next(p for p in ps if len(p["variants"]) == 1 and not p["variants"][0]["available"])
for what, p in (("in stock", inn), ("sold out", out)):
    for base in (S, SHOP):
        c, h, b = req(f"{base}/cart/add.js", {"items": [{"id": p["variants"][0]["id"], "quantity": 1}]}, acc="application/json")
        print("add.js", what, base[-22:], c, mask(b[:220].replace("\n", " ")))
        time.sleep(1)
