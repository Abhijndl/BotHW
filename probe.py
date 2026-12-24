#!/usr/bin/env python3
"""Whiff Culture: Buy Now item, the native checkout route and what the pop-up does (read only)."""
import re
from urllib.parse import urljoin
from curl_cffi import requests as rq

SITE = "https://www.whiffculture.com"
s = rq.Session(impersonate="chrome")
seen = {}
for path in ("/products/rasasi-hawas-partial", "/cart"):
    r = s.get(SITE + path, timeout=30)
    for j in sorted(set(re.findall(r'(/_next/static/[^"\'\\\s]+?\.js)', r.text))):
        if j not in seen:
            seen[j] = s.get(urljoin(SITE, j), timeout=30).text


def show(title, pat, before, after, n=6):
    print(f"\n##### {title}")
    k = 0
    for j, b in seen.items():
        for m in re.finditer(pat, b):
            k += 1
            if k > n:
                return
            print(f"[{j.rsplit('/', 1)[-1]} @{m.start()}] {b[max(0, m.start() - before):m.end() + after]}\n")


show("native checkout", r"/api/checkout/native", 1500, 1500, 3)
show("Buy Now on the product page", r"\beU\(", 900, 500, 6)
show("add to cart on the product page", r"\bef\(\{", 200, 700, 3)
show("cart store", r"addItem:\(?\w+", 600, 900, 2)
show("cart page and drawer checkout", r"onClick:\(\)=>\{?(?:v|E)\(", 100, 300, 6)
b = next(b for j, b in seen.items() if "FlexypeCheckoutModal:()=>A" in b)
i = b.find("p.has(e.origin)")
print("\n##### pop-up messages\n", b[i - 200:i + 7000])
