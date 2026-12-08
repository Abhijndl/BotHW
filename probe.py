#!/usr/bin/env python3
"""Probe #100: which live Shopify collection holds Whiff Culture's partials (and sale/testers)."""
import gzip, json, re, time, urllib.error, urllib.request

T0 = time.time()
UA = "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"
SHOP = "https://0dzeak-1m.myshopify.com"
SITE = "https://www.whiffculture.com"


def log(*a):
    print(f"[{time.time() - T0:6.1f}s]", *a, flush=True)


def get(url, headers=None, timeout=25):
    h = {"User-Agent": UA, "Accept": "application/json", "Accept-Encoding": "gzip"}
    h.update(headers or {})
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=timeout) as r:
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


def next_list(slug):
    c, t, h = get(f"{SITE}/collections/{slug}", {"RSC": "1", "Accept": "text/x-component"})
    i = t.find('"initialProducts":')
    arr = json.JSONDecoder().raw_decode(t, i + len('"initialProducts":'))[0] if i >= 0 else []
    return {p.get("slug"): any(v.get("inStock") is True for v in p.get("variants") or []) for p in arr if isinstance(p, dict)}, h.get("Age")


cols = []
for page in range(1, 6):
    c, t, h = get(f"{SHOP}/collections.json?limit=250&page={page}")
    try:
        cs = json.loads(t).get("collections") or []
    except Exception:
        log(f"[COLS] page {page}: {c} {t[:200]}")
        break
    cols += cs
    if len(cs) < 250:
        break
log(f"[COLS] {len(cols)} collections")
for col in cols:
    if re.search(r"(?i)partial|sale|flash|tester|deal|offer|clearance", f"{col.get('handle')} {col.get('title')}"):
        log(f"[COLS] {col.get('handle')!r} title={col.get('title')!r} count={col.get('products_count')} updated={col.get('updated_at')}")

pages = {}
for slug in ("partial-bottles", "sale", "testers"):
    pages[slug] = next_list(slug)
    log(f"[NEXT {slug}] {len(pages[slug][0])} items, {sum(pages[slug][0].values())} in stock, Age={pages[slug][1]}")

cands = [c_["handle"] for c_ in cols if re.search(r"(?i)partial|sale|flash|tester", f"{c_.get('handle')} {c_.get('title')}")][:14]
for handle in cands:
    live = {}
    for page in range(1, 5):
        c, t, h = get(f"{SHOP}/collections/{handle}/products.json?limit=250&page={page}")
        try:
            ps = json.loads(t).get("products") or []
        except Exception:
            break
        live.update({p["handle"]: any(v.get("available") for v in p.get("variants") or []) for p in ps})
        if len(ps) < 250:
            break
    for slug, (nxt, age) in pages.items():
        both = set(nxt) & set(live)
        if both:
            log(f"[MATCH] shopify {handle!r} ({len(live)} items, {sum(live.values())} in stock) vs page {slug!r} ({len(nxt)}): "
                f"common={len(both)} page-only={len(set(nxt) - set(live))} live-only={len(set(live) - set(nxt))} | "
                f"page in/live out={sorted(k for k in both if nxt[k] and not live[k])[:8]} | page out/live in={sorted(k for k in both if live[k] and not nxt[k])[:8]}")

c, t, h = get(f"{SITE}/api/stock?handle=ahmed-al-maghribi-kaaf-partial")
try:
    d = json.loads(t)
    log("[API] keys:", list(d), "available:", d.get("available"), "variants:", json.dumps(d.get("variants"))[:400],
        "variantDetails:", json.dumps(d.get("variantDetails"))[:300], "sizes:", json.dumps(d.get("sizes"))[:200])
except Exception as e:
    log("[API]", c, t[:300])
log("done")
