#!/usr/bin/env python3
"""Probe #91: how Minifygram's new site (TanStack Start on Lovable) loads products and stock."""
import gzip, json, re, time, urllib.error, urllib.request
from urllib.parse import urljoin

T0 = time.time()
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
B = "https://minifygram.com"


def log(*a):
    print(f"[{time.time() - T0:6.1f}s]", *a, flush=True)


def get(url, headers=None, timeout=25, data=None, method=None):
    h = {"User-Agent": UA, "Accept": "*/*", "Accept-Encoding": "gzip"}
    h.update(headers or {})
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=h, data=data, method=method), timeout=timeout) as r:
            b, hd, code = r.read(), dict(r.headers), r.status
    except urllib.error.HTTPError as e:
        b, hd, code = e.read() or b"", dict(e.headers or {}), e.code
    except Exception as e:
        return 0, f"{type(e).__name__}: {e}", {}
    if "gzip" in (hd.get("Content-Encoding") or "").lower():
        try:
            b = gzip.decompress(b)
        except Exception:
            pass
    return code, b.decode("utf-8", "replace"), hd


def around(t, pat, n=3, w=300):
    out = []
    for m in re.finditer(pat, t):
        out.append(t[max(0, m.start() - w):m.end() + w].replace("\n", " "))
        if len(out) >= n:
            break
    return out


code, home, hd = get(B + "/")
for k in ("__TSR", "$_TSR", "dehydrated", "__staticRouter", "price_inr", "product_skus", "available", "slug", "supabase",
          "_serverFn", "serverFn", "createServerFn", "/api/", "hot-wheels", "Hot Wheels"):
    log(f"[HOME] count {k!r}: {home.count(k)}")
for s in around(home, r'price_inr|"available"', 2, 400):
    log("[HOME] around:", s)
links = sorted(set(re.findall(r'href="(/[^"#?]{1,80})"', home)))
log("[HOME] links:", links[:80])

# js: server functions and fetch targets
assets = sorted(set(urljoin(B, a) for a in re.findall(r'(?:src|href)="([^"]+\.js)"', home)))
seen_js = {}
for a in assets:
    c, t, _ = get(a)
    seen_js[a] = t
    for m in re.findall(r'["\'](/assets/[^"\']+\.js)["\']', t):
        u = urljoin(B, m)
        if u not in seen_js and len(seen_js) < 120:
            c2, t2, _ = get(u)
            seen_js[u] = t2
log(f"[JS] {len(seen_js)} files")
for u, t in seen_js.items():
    hits = around(t, r'_serverFn|createServerFn|functionId|/functions/v1|supabase|rest/v1|product_skus|fetch\(["\'`]/', 3, 160)
    if hits:
        log(f"[JS] {u.rsplit('/', 1)[-1]} len={len(t)}")
        for h in hits:
            log("      ", h)

# listing pages and a product page
for path in ("/shop", "/products", "/collections", "/category/diecast", "/brand/hot-wheels", "/search?q=hot%20wheels",
             "/product/hw-mainline-4-card-display-stand", "/product/2016-ford-gt-race"):
    c, t, h = get(B + path, {"Accept": "text/html"})
    log(f"[PAGE] {path}: {c} len={len(t)} price_inr={t.count('price_inr')} available={t.count('available')} "
        f"slug={t.count('slug')} TSR={t.count('TSR')} soldout={len(re.findall(r'(?i)sold out', t))}")
    for s in around(t, r'price_inr|"available"|"stock"', 2, 300):
        log("      ", s)
log("done")
