#!/usr/bin/env python3
"""Sovereign partials list check; Whiff partial timestamps around the 18 Dec 23:26 IST drop."""
import json, urllib.request
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"
def get(u):
    req = urllib.request.Request(u, headers={"User-Agent": UA, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()[:300]
    except Exception as e:
        return 0, repr(e).encode()
for q in ["partials=only&limit=1000&page=1", "limit=5&page=1", "category=partials&limit=50"]:
    c, b = get(f"https://www.sovereignscents.in/api/products?{q}")
    print("SOV", q, c, len(b))
    try:
        d = json.loads(b)
        print("  keys", list(d)[:10] if isinstance(d, dict) else type(d), "success", d.get("success") if isinstance(d, dict) else None)
        ps = d.get("products") if isinstance(d, dict) else None
        print("  products", len(ps) if isinstance(ps, list) else ps, "pagination", d.get("pagination") if isinstance(d, dict) else None)
        if isinstance(ps, list) and ps:
            p = ps[0]; print("  sample keys", sorted(p)[:40]); print("  sample", {k: p.get(k) for k in ("name", "brand", "category", "isPartial", "partial", "type", "tags", "inStock")})
    except Exception as e:
        print("  not json", b[:200])
for u in ["https://www.sovereignscents.in/shop?collection=partials"]:
    c, b = get(u); print("SOVPAGE", c, len(b), b.count(b"partial"))
c, b = get("https://0dzeak-1m.myshopify.com/collections/partial-sale/products.json?limit=250")
ps = json.loads(b)["products"]
rows = []
for p in ps:
    vu = max((v.get("updated_at") or "") for v in p["variants"])
    rows.append((vu, p["handle"], p.get("published_at"), p.get("created_at"), p.get("updated_at"), any(v["available"] for v in p["variants"])))
for r in sorted(rows)[-45:]:
    print("WH", *r)
