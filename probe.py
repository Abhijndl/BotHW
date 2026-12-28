#!/usr/bin/env python3
"""Whiff Culture: is everything really sold out on the live store?"""
import json, time, re, urllib.request, urllib.error
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"


class NoRedir(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


op = urllib.request.build_opener(NoRedir)


def get(u, follow=True):
    try:
        f = urllib.request.urlopen if follow else op.open
        with f(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=25) as r:
            return r.status, r.geturl(), dict(r.headers), r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, u, dict(e.headers or {}), ""
    except Exception as e:
        return type(e).__name__, u, {}, ""


SHOP = "https://0dzeak-1m.myshopify.com"
for coll in ("partial-sale", "flash-sale", "testers"):
    c, u, h, b = get(f"{SHOP}/collections/{coll}/products.json?limit=250&_={int(time.time()*1000)}", follow=False)
    print(coll, "live", c, h.get("Location", ""))
    if c == 200:
        ps = json.loads(b)["products"]
        av = [p for p in ps if any(v.get("available") for v in p["variants"])]
        print("  products", len(ps), "available", len(av))
        for p in ps[:4]:
            print("   ", p["handle"], [v.get("available") for v in p["variants"]][:3], p.get("published_at"), p.get("updated_at"))
    time.sleep(2)
for path in ("/collections/partial-bottles", "/collections/sale", "/collections/testers"):
    c, u, h, b = get("https://www.whiffculture.com" + path)
    sold = len(re.findall(r'sold.?out', b, re.I))
    addc = len(re.findall(r'add.?to.?cart', b, re.I))
    at = len(re.findall(r'availableForSale\\?"\s*:\s*true', b))
    af = len(re.findall(r'availableForSale\\?"\s*:\s*false', b))
    print(path, c, u, "len", len(b), "soldout", sold, "addtocart", addc, "aFS true/false", at, af)
    time.sleep(2)
c, u, h, b = get(SHOP + "/", follow=False)
print("shop root", c, h.get("Location", ""))
c, u, h, b = get(SHOP + "/products.json?limit=250")
if c == 200:
    ps = json.loads(b)["products"]
    print("all products page1", len(ps), "available", sum(1 for p in ps if any(v.get("available") for v in p["variants"])))
