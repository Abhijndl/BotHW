#!/usr/bin/env python3
"""Whiff: sold out for real, or a store-side glitch?"""
import json, re, time, urllib.request, urllib.error
import perfume_main as P
S, SHOP = "https://www.whiffculture.com", P.WHIFF_SHOP
def g(u, lang=None, acc="application/json"):
    h = {"User-Agent": P.UA, "Accept": acc}
    if lang: h["Accept-Language"] = lang
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers=h), timeout=20) as r:
            return r.status, r.geturl(), r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, u, ""
    except Exception as e:
        return type(e).__name__, u, ""
for lang in (None, "en-IN"):
    c, u, b = g(f"{SHOP}/products.json?limit=250&_={int(time.time()*1000)}", lang)
    ps = json.loads(b)["products"] if c == 200 else []
    print("all products, lang", lang, c, len(ps), "available", sum(1 for p in ps if any(v.get("available") for v in p["variants"])))
    for h in ("rasasi-hawas-partial", "versace-eros-edt-tester"):
        for base in (SHOP, S):
            c, u, b = g(f"{base}/products/{h}.js?_={int(time.time()*1000)}", lang)
            try:
                d = json.loads(b); print("  ", base[-20:], h, c, "available", d.get("available"), [v.get("available") for v in d.get("variants", [])])
            except Exception:
                print("  ", base[-20:], h, c, u, "not json", b[:80].replace("\n", " "))
            time.sleep(1)
c, u, b = g(f"{S}/products/rasasi-hawas-partial", None, "text/html")
print("page", c, u, len(b))
for m in re.finditer(r'sold.?out', b, re.I):
    print("   ...", b[max(0, m.start() - 160):m.end() + 40].replace("\n", " ")[:220])
    break
for k in ('"available":', 'availableForSale', 'inStock', 'Shopify.shop', 'myshopify', '__NEXT_DATA__', 'self.__next_f', 'cdn.shopify.com/s/files', 'ProductJson', 'application/ld+json', 'InStock', 'OutOfStock'):
    print("  key", k, b.count(k))
i = b.find('application/ld+json')
if i >= 0:
    print("  ld:", b[i:i + 900].replace("\n", " "))
c, u, b = g(f"{S}/collections/testers", None, "text/html")
print("coll", c, u, len(b), "InStock", b.count("InStock"), "OutOfStock", b.count("OutOfStock"), "next_f", b.count("self.__next_f"))
i = b.find('"products"')
print("  products key:", b[max(0, i - 200):i + 600].replace("\n", " ") if i >= 0 else "none")
