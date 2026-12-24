#!/usr/bin/env python3
"""Whiff Culture: the site's checkout call (Flexype vs Shopify) in full."""
import re
from urllib.parse import urljoin
from curl_cffi import requests as rq

SITE = "https://www.whiffculture.com"
s = rq.Session(impersonate="chrome")
r = s.get(f"{SITE}/products/rasasi-hawas-partial", timeout=30)
for j in sorted(set(re.findall(r'["\'](/_next/static/[^"\']+?layout[^"\']*?\.js)', r.text))):
    b = s.get(urljoin(SITE, j), timeout=30).text
    i = b.find("openCheckout:async")
    if i >= 0:
        print(j, "\n", b[i:i + 3200], "\n")
        k = b.find("flexy-checkout-request")
        print("FLEXY", b[max(0, k - 1500):k + 600])
        break
