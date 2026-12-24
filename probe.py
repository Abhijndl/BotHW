#!/usr/bin/env python3
"""Whiff Culture: item format for the site's own checkout call, link parameters, FlexyPe settings (read only)."""
import re
from urllib.parse import urljoin
from curl_cffi import requests as rq

SITE = "https://www.whiffculture.com"
s = rq.Session(impersonate="chrome")
seen = {}
for path in ("/products/rasasi-hawas-partial", "/cart", "/collections/partial-bottles"):
    r = s.get(SITE + path, timeout=30)
    print("PAGE", path, r.status_code, len(r.text))
    for j in sorted(set(re.findall(r'(/_next/static/[^"\'\\\s]+?\.js)', r.text))):
        if j not in seen:
            try:
                seen[j] = s.get(urljoin(SITE, j), timeout=30).text
            except Exception as e:
                print("  skip", j, type(e).__name__)
print("chunks", len(seen), sum(map(len, seen.values())))

print("\n##### openCheckout call sites")
for j, b in seen.items():
    for m in re.finditer(r"openCheckout|\bcheckoutBySession\b", b):
        a = max(0, m.start() - 500)
        print(f"\n[{j.rsplit('/', 1)[-1]} @{m.start()}] {b[a:m.start() + 500]}")

print("\n##### URL parameters the site reads")
for j, b in seen.items():
    for m in re.finditer(r'(?:searchParams|URLSearchParams\([^)]*\)|\b\w{1,2})\.get\("([\w-]{2,40})"\)', b):
        print(f"[{j.rsplit('/', 1)[-1]}] {m.group(1)}: {b[max(0, m.start() - 80):m.end() + 80]}")

print("\n##### FlexyPe settings in the page")
for j, b in seen.items():
    i = b.find("JSON.parse('{\"Bv\"")
    if i >= 0:
        e = b.find("}')", i)
        print(f"[{j.rsplit('/', 1)[-1]}] {b[i:e + 3]}")

print("\n##### /api/ calls")
for j, b in seen.items():
    for m in re.finditer(r'"(/api/[\w/\-?=&]+)"', b):
        print(f"[{j.rsplit('/', 1)[-1]}] {m.group(1)}")
