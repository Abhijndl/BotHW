#!/usr/bin/env python3
"""Whiff Culture: how does the site's own Buy Now checkout work (Breeze?)"""
import re
from urllib.parse import urljoin
from curl_cffi import requests as rq

SITE = "https://www.whiffculture.com"
s = rq.Session(impersonate="chrome")
KEYS = ["breeze", "juspay", "cashfree", "razorpay", "payu", "phonepe", "snapmint", "gokwik", "shopflo",
        "checkouturl", "/checkouts/", "myshopify", "cartcreate", "buynow", "buy now", "hdfc", "card"]


def ctx(text, k, n=4, w=140):
    out, t = [], text.lower()
    i = t.find(k.lower())
    while i >= 0 and len(out) < n:
        out.append(text[max(0, i - w):i + w].replace("\n", " "))
        i = t.find(k.lower(), i + 1)
    return out


r = s.get(f"{SITE}/products/rasasi-hawas-partial", timeout=30)
for k in ("breeze", "snapmint"):
    for c in ctx(r.text, k):
        print(f"[page {k}] {c}\n")
srcs = sorted(set(re.findall(r'["\'](/_next/static/[^"\']+?\.js)', r.text)))
ext = sorted(set(u for u in re.findall(r'["\'](https?://[^"\'\s]+?\.js[^"\'\s]*)', r.text) if "whiffculture" not in u))
print("chunks", len(srcs), "external js", ext[:40])
seen = set()
for j in srcs:
    b = s.get(urljoin(SITE, j), timeout=30).text
    for k in KEYS:
        if k in ("card", "buy now", "buynow", "hdfc"):
            continue
        if k in b.lower():
            seen.add(k)
            for c in ctx(b, k, 3):
                print(f"[{j.split('/')[-1]} {k}] {c}\n")
print("keys in chunks", seen)
for u in ext:
    try:
        b = s.get(u, timeout=30).text
        print("EXT", u, len(b), [k for k in KEYS if k in b.lower()])
    except Exception as e:
        print("EXT", u, repr(e)[:80])
