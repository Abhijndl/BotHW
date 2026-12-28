#!/usr/bin/env python3
"""Whiff: why the page reader fails, and which stock the site itself shows."""
import json, re, time, urllib.request
import perfume_main as P
S = "https://www.whiffculture.com"
for path in ("partial-bottles", "partial-sale", "sale", "flash-sale", "testers"):
    for hd, acc in (({"RSC": "1"}, "text/x-component"), ({}, "text/html")):
        info = {}
        try:
            code, body = P.get(f"{S}/collections/{path}", timeout=20, accept=acc, headers=hd, info=info)
        except Exception as e:
            print(path, hd, type(e).__name__); continue
        try:
            ps = P.page_products(body)
        except ValueError as e:
            ps = "ValueError"
        keys = sorted(set(re.findall(r'"(initial\w*|products|items|inStock|availableForSale|available)"\s*:', body)))[:12]
        n = len(ps) if isinstance(ps, list) else ps
        ins = sum(1 for p in ps for v in p.get("variants") or [] if isinstance(v, dict) and v.get("inStock") is True) if isinstance(ps, list) else "-"
        print(path, "RSC" if hd else "html", code, "len", len(body), "products", n, "inStock vars", ins, "keys", keys,
              "x-matched-path", info.get("x-matched-path", info.get("X-Matched-Path", "")))
        if not isinstance(ps, list) and hd:
            j = body.find("inStock")
            print("   around inStock:", body[max(0, j - 300):j + 80].replace("\n", " ")[:400] if j >= 0 else "none")
        time.sleep(1.5)
for h in ("rasasi-hawas-partial", "mykonos-reflection-flash-sale", "versace-eros-edt-tester"):
    code, body = P.get(f"{S}/products/{h}", timeout=20, accept="text/html")
    t = "".join(json.loads(f'"{s}"') for s in re.findall(r'self\.__next_f\.push\(\[1,"((?:[^"\\]|\\.)*)"\]\)', body)) or body
    print(h, code, "inStock true/false", len(re.findall(r'"inStock":true', t)), len(re.findall(r'"inStock":false', t)),
          "soldout words", len(re.findall(r'sold.?out', t, re.I)), "add to cart", len(re.findall(r'add to cart', t, re.I)))
    time.sleep(1.5)
for lang in ("en", "en-US", "en-IN", "hi-IN", "en-GB"):
    req = urllib.request.Request(f"{P.WHIFF_SHOP}/collections/testers/products.json?limit=250&_={int(time.time()*1000)}",
                                 headers={"User-Agent": P.UA, "Accept-Language": lang})
    with urllib.request.urlopen(req, timeout=20) as r:
        ps = json.loads(r.read())["products"]
    print("lang", lang, "testers available", sum(1 for p in ps if any(v.get("available") for v in p["variants"])))
    time.sleep(1)
