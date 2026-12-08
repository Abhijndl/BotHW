#!/usr/bin/env python3
"""Probe #98: why Whiff Culture's KAAF page says SOLD OUT while its data says inStock - which field drives the box."""
import gzip, json, re, time, urllib.error, urllib.request
from urllib.parse import urljoin

T0 = time.time()
UA = "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"
SITE = "https://www.whiffculture.com"
SLUG = "ahmed-al-maghribi-kaaf-partial"


def log(*a):
    print(f"[{time.time() - T0:6.1f}s]", *a, flush=True)


def get(url, headers=None, timeout=25):
    h = {"User-Agent": UA, "Accept": "*/*", "Accept-Encoding": "gzip"}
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


def flat(body):
    parts = re.findall(r'self\.__next_f\.push\(\[1,"((?:[^"\\]|\\.)*)"\]\)', body)
    return "".join(json.loads(f'"{s}"') for s in parts) if parts else body


def objects_with(text, needle, n=3):
    """Decode the JSON objects that contain needle (walk back to an opening brace that parses)."""
    out, start = [], 0
    dec = json.JSONDecoder()
    while len(out) < n:
        i = text.find(needle, start)
        if i < 0:
            break
        start = i + 1
        j = i
        best = None
        for _ in range(400):
            j = text.rfind("{", 0, j)
            if j < 0:
                break
            try:
                obj, end = dec.raw_decode(text, j)
                if end > i and isinstance(obj, dict):
                    best = obj
                    if "variants" in obj or "slug" in obj:
                        break
            except ValueError:
                pass
        if best is not None and best not in out:
            out.append(best)
    return out


def short(o):
    if isinstance(o, dict):
        return {k: (short(v) if k not in ("description", "notes", "story", "body", "content") else f"<{len(str(v))} chars>") for k, v in o.items()}
    if isinstance(o, list):
        return [short(x) for x in o[:6]]
    if isinstance(o, str) and len(o) > 160:
        return o[:160] + "…"
    return o


c, rsc, h = get(f"{SITE}/products/{SLUG}", {"RSC": "1", "Accept": "text/x-component"})
log(f"[PDP-RSC] {c} len={len(rsc)} date={h.get('Date')} age={h.get('Age')} cache={h.get('X-Vercel-Cache')} id={h.get('X-Vercel-Id')}")
for o in objects_with(rsc, f'"slug":"{SLUG}"', 2):
    log("[PDP-RSC] product:", json.dumps(short(o))[:3500])
for k in ("inStock", "availableForSale", "quantityAvailable", "totalInventory", "soldOut", "isSoldOut", "inventory",
          "outOfStock", "stock", "available"):
    hits = re.findall(rf'"{k}":([^,}}\]]{{1,30}})', rsc)
    if hits:
        log(f"[PDP-RSC] {k}: {hits[:12]}")

c, html, h = get(f"{SITE}/products/{SLUG}", {"Accept": "text/html"})
txt = flat(html)
log(f"[PDP-HTML] {c} len={len(html)} date={h.get('Date')} age={h.get('Age')} cache={h.get('X-Vercel-Cache')}")
for pat in (r"(?i)currently sold out", r"(?i)temporarily out of stock", r"(?i)fresh retail juice", r"(?i)sold out", r"(?i)add to cart|buy it now"):
    log(f"[PDP-HTML] /{pat}/ in raw html x{len(re.findall(pat, html))}, in flight data x{len(re.findall(pat, txt))}")

scripts = list(dict.fromkeys(urljoin(SITE, s) for s in re.findall(r'<script[^>]+src="([^"]+)"', html)))
log(f"[JS] {len(scripts)} scripts")
for u in scripts:
    c, t, _ = get(u, timeout=20)
    for pat in (r"(?i)currently sold out", r"(?i)fresh retail juice", r"quantityAvailable|availableForSale|totalInventory",
                r"/api/[a-zA-Z0-9_/\-]+", r"myshopify\.com|storefront|X-Shopify-Storefront-Access-Token"):
        ms = list(re.finditer(pat, t))
        if ms:
            log(f"[JS] {u.rsplit('/', 1)[-1][:50]} /{pat[:30]}/ x{len(ms)}")
            for m in ms[:2]:
                log("      ", t[max(0, m.start() - 350):m.end() + 250].replace("\n", " "))

for path in (f"/api/products/{SLUG}", f"/api/product/{SLUG}", f"/api/stock/{SLUG}", f"/api/inventory?handle={SLUG}",
             f"/products/{SLUG}.js", f"/products/{SLUG}.json"):
    c, t, h = get(SITE + path, {"Accept": "application/json"}, timeout=15)
    log(f"[TRY] {path}: {c} ct={h.get('Content-Type')} :: {t[:300]}")
log("done")
