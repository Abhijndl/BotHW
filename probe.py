#!/usr/bin/env python3
"""Probe #99: Whiff Culture's live Shopify stock (what its product page itself checks) vs its cached pages."""
import gzip, json, re, time, urllib.error, urllib.request

T0 = time.time()
UA = "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"
SHOP = "https://0dzeak-1m.myshopify.com"
SITE = "https://www.whiffculture.com"
SLUG = "ahmed-al-maghribi-kaaf-partial"


def log(*a):
    print(f"[{time.time() - T0:6.1f}s]", *a, flush=True)


def get(url, headers=None, timeout=25):
    h = {"User-Agent": UA, "Accept": "application/json", "Accept-Encoding": "gzip", "Origin": SITE, "Referer": SITE + "/"}
    h.update(headers or {})
    t = time.time()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=timeout) as r:
            b, hd, code, fin = r.read(), dict(r.headers), r.status, r.geturl()
    except urllib.error.HTTPError as e:
        b, hd, code, fin = e.read() or b"", dict(e.headers or {}), e.code, url
    except Exception as e:
        return 0, f"{type(e).__name__}: {e}", {}, url, time.time() - t
    if "gzip" in (hd.get("Content-Encoding") or "").lower():
        try:
            b = gzip.decompress(b)
        except Exception:
            pass
    return code, b.decode("utf-8", "replace"), hd, fin, time.time() - t


def hh(h):
    return {k: h.get(k) for k in ("Age", "Cache-Control", "X-Cache", "CF-Cache-Status", "Access-Control-Allow-Origin",
                                   "X-Shopify-Stage", "X-Request-Id", "Retry-After") if h.get(k)}


c, t, h, fin, dt = get(f"{SHOP}/products/{SLUG}.js")
log(f"[ONE] {c} {dt:.2f}s final={fin} {hh(h)}")
try:
    p = json.loads(t)
    log("[ONE] available:", p.get("available"), [(v.get("title"), v.get("available"), v.get("price")) for v in p.get("variants") or []])
except Exception:
    log("[ONE] body:", t[:300])
c, t, h, fin, dt = get(f"{SITE}/api/stock?handle={SLUG}")
log(f"[API] {c} {dt:.2f}s {hh(h)} :: {t[:500]}")

for coll in ("partial-bottles", "sale", "testers"):
    c, t, h, fin, dt = get(f"{SHOP}/collections/{coll}/products.json?limit=250")
    log(f"[COLL {coll}] {c} {dt:.2f}s final={fin} {hh(h)}")
    try:
        ps = json.loads(t).get("products") or []
        inn = [p for p in ps if any(v.get("available") for v in p.get("variants") or [])]
        log(f"[COLL {coll}] products={len(ps)} in stock={len(inn)}")
        k = [p for p in ps if p.get("handle") == SLUG]
        if k:
            log(f"[COLL {coll}] KAAF:", [(v.get("title"), v.get("available")) for v in k[0].get("variants") or []])
    except Exception:
        log(f"[COLL {coll}] body:", t[:300])

# the cached Next page, for comparison, item by item
c, t, h, fin, dt = get(f"{SITE}/collections/partial-bottles", {"RSC": "1", "Accept": "text/x-component"})
i = t.find('"initialProducts":')
arr = json.JSONDecoder().raw_decode(t, i + len('"initialProducts":'))[0] if i >= 0 else []
nxt = {p.get("slug"): any(v.get("inStock") is True for v in p.get("variants") or []) for p in arr if isinstance(p, dict)}
c, t2, h2, fin2, dt2 = get(f"{SHOP}/collections/partial-bottles/products.json?limit=250")
try:
    live = {p["handle"]: any(v.get("available") for v in p.get("variants") or []) for p in json.loads(t2).get("products") or []}
except Exception:
    live = {}
both = set(nxt) & set(live)
log(f"[CMP] next page made Age={h.get('Age')}: {len(nxt)} items ({sum(nxt.values())} in stock); live: {len(live)} ({sum(live.values())} in stock); common {len(both)}")
log("[CMP] page says in stock, live says sold out:", sorted(k for k in both if nxt[k] and not live[k])[:30])
log("[CMP] page says sold out, live says in stock:", sorted(k for k in both if live[k] and not nxt[k])[:30])
log("[CMP] only on page:", sorted(set(nxt) - set(live))[:15], " only live:", sorted(set(live) - set(nxt))[:15])

# how hard can it be read: 20 quick reads of the live collection
codes = []
for n in range(20):
    c, t, h, fin, dt = get(f"{SHOP}/collections/partial-bottles/products.json?limit=250&_={int(time.time() * 1000)}")
    codes.append((c, round(dt, 2), h.get("Age"), h.get("X-Cache") or h.get("CF-Cache-Status")))
    time.sleep(1.5)
log("[RATE] 20 reads 1.5 s apart:", codes)
log("done")
