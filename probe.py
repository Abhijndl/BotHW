#!/usr/bin/env python3
"""Whiff Culture: which checkout and payment gateways does the site use vs our /cart link?"""
import json, re
from urllib.parse import urljoin
from curl_cffi import requests as rq

SITE = "https://www.whiffculture.com"
SHOP = "https://0dzeak-1m.myshopify.com"
KEYS = ["cashfree", "razorpay", "payu", "phonepe", "juspay", "paytm", "easebuzz", "ccavenue", "gokwik",
        "shopflo", "fastrr", "shiprocket", "snapmint", "simpl", "zaakpay", "cashify", "breeze", "checkout.shopify",
        "checkouturl", "cartcreate", "webUrl", "/checkouts/", "magic checkout", "stripe", "pinelabs", "plural"]
s = rq.Session(impersonate="chrome")


def hits(text):
    t = text.lower()
    return {k: t.count(k.lower()) for k in KEYS if k.lower() in t}


def ctx(text, k, n=3, w=90):
    out, t = [], text.lower()
    i = t.find(k.lower())
    while i >= 0 and len(out) < n:
        out.append(text[max(0, i - w):i + w].replace("\n", " "))
        i = t.find(k.lower(), i + 1)
    return out


# an in-stock variant from the live store
prods = s.get(f"{SHOP}/collections/partial-sale/products.json?limit=50", timeout=30).json()["products"]
p = next(p for p in prods if any(v["available"] for v in p["variants"]))
v = next(v for v in p["variants"] if v["available"])
print("product", p["handle"], "variant", v["id"])

# 1. the site's own pages and scripts
for url in (SITE + "/", f"{SITE}/products/{p['handle']}", SITE + "/cart"):
    r = s.get(url, timeout=30)
    print("\nPAGE", url, r.status_code, r.url, len(r.text))
    print("  hits", hits(r.text))
    js = sorted(set(re.findall(r'(?:src|href)="(/_next/static/[^"]+\.js)"', r.text)))
    ext = sorted(set(re.findall(r'src="(https?://[^"]+)"', r.text)))
    print("  external scripts", [e for e in ext if "whiffculture" not in e][:30])
    allj = {}
    for j in js:
        try:
            b = s.get(urljoin(SITE, j), timeout=30).text
        except Exception:
            continue
        h = hits(b)
        if h:
            allj[j] = h
            for k in h:
                if k in ("cartcreate", "checkouturl", "webUrl", "/checkouts/", "gokwik", "shopflo", "razorpay",
                         "cashfree", "payu", "phonepe", "juspay", "snapmint", "simpl", "fastrr", "shiprocket", "breeze"):
                    for c in ctx(b, k, 2):
                        print(f"    [{j.split('/')[-1]} {k}] {c}")
    print("  js hits", json.dumps(allj)[:1500])

# 2. our link: where does /cart/VARIANT:1 go?
for base in (SHOP, SITE):
    url = f"{base}/cart/{v['id']}:1"
    print("\nCART LINK", url)
    r = s.get(url, timeout=30, allow_redirects=False)
    hop = 0
    while r.status_code in (301, 302, 303, 307, 308) and hop < 8:
        loc = urljoin(r.url, r.headers.get("location", ""))
        print("  ", r.status_code, "->", loc[:160])
        r = s.get(loc, timeout=30, allow_redirects=False)
        hop += 1
    print("  final", r.status_code, r.url[:160], len(r.text))
    print("  hits", hits(r.text))
    for k in ("cashfree", "razorpay", "payu", "phonepe", "gokwik", "shopflo", "juspay", "snapmint", "paymentmethod"):
        for c in ctx(r.text, k, 2):
            print(f"    [{k}] {c}")
    names = sorted(set(re.findall(r'"(?:name|displayName|paymentMethodName|label)"\s*:\s*"([^"]{3,60})"', r.text)))
    print("  names", [n for n in names if re.search(r"pay|card|upi|cash|razor|gateway|netbank|wallet", n, re.I)][:40])
