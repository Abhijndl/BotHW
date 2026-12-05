#!/usr/bin/env python3
"""Probe #93: (A) Minifygram's server functions and how its pages load products;
(B) FirstCry app links, add-to-cart / buy-now flows and coupon info."""
import gzip, json, re, time, urllib.error, urllib.parse, urllib.request
from urllib.parse import urljoin

T0 = time.time()
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
MUA = "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"
MG = "https://minifygram.com"


def log(*a):
    print(f"[{time.time() - T0:6.1f}s]", *a, flush=True)


def get(url, headers=None, timeout=40, data=None, method=None, ua=UA):
    h = {"User-Agent": ua, "Accept": "*/*", "Accept-Encoding": "gzip"}
    h.update(headers or {})
    t = time.time()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=h, data=data, method=method), timeout=timeout) as r:
            b, hd, code, fin = r.read(), dict(r.headers), r.status, r.geturl()
    except urllib.error.HTTPError as e:
        b, hd, code, fin = e.read() or b"", dict(e.headers or {}), e.code, url
    except Exception as e:
        return 0, f"{type(e).__name__}: {e}", {}, time.time() - t, url
    if "gzip" in (hd.get("Content-Encoding") or "").lower():
        try:
            b = gzip.decompress(b)
        except Exception:
            pass
    return code, b.decode("utf-8", "replace"), hd, time.time() - t, fin


def ctx(t, pat, n=3, w=220, flags=0):
    out = []
    for m in re.finditer(pat, t, flags):
        out.append(t[max(0, m.start() - w):m.end() + w].replace("\n", " "))
        if len(out) >= n:
            break
    return out


# ---------- A: Minifygram ----------
code, home, _, _, _ = get(MG + "/", {"Accept": "text/html"})
c, cat, _, _, _ = get(MG + "/category/diecast", {"Accept": "text/html"})
js = {}
q = sorted(set(urljoin(MG, a) for a in re.findall(r'(?:src|href)="([^"]+\.js)"', home + cat)))
q += [MG + p for p in re.findall(r'"(/assets/[^"]+\.js)"', cat)]
while q and len(js) < 160:
    u = q.pop(0)
    if u in js:
        continue
    cc, tt, _, _, _ = get(u, timeout=30)
    js[u] = tt
    for m in re.findall(r'["\'`](?:\./|/assets/)([A-Za-z0-9_.\-]+\.js)["\'`]', tt):
        v = urljoin(MG + "/assets/", m)
        if v not in js and v not in q:
            q.append(v)
log(f"[MG-JS] {len(js)} files: " + ", ".join(sorted(u.rsplit('/', 1)[-1] for u in js))[:3000])
for u, tt in js.items():
    name = u.rsplit("/", 1)[-1]
    for pat in (r'supabase\.co|createClient\(|VITE_SUPABASE|SUPABASE_URL|\.from\("products"\)|from\("product',
                r'ur\("[0-9a-f]{64}"\)'):
        for s in ctx(tt, pat, 4, 260):
            if "category._slug" in name or "ProductCard" in name or "supabase" in pat or "product" in s.lower():
                log(f"[MG-GREP] {name} /{pat[:24]}/ :: {s}")
for name_pat in ("category._slug", "ProductCard", "product._slug", "brand._slug"):
    for u, tt in js.items():
        if name_pat in u:
            log(f"[MG-FILE] {u.rsplit('/', 1)[-1]} len={len(tt)} :: {tt[:2500]}")

ids = []
for tt in js.values():
    for m in re.finditer(r'Dn\(\{method:"(GET|POST)"\}\)(?:\.middleware\(\[[^\]]*\]\))?\.handler\(ur\("([0-9a-f]{64})"\)\)', tt):
        ids.append((m.group(1), m.group(2)))
ids = list(dict.fromkeys(ids))
log(f"[MG-FN] {len(ids)} ids: {ids}")
for meth, fid in ids:
    if meth != "GET":
        continue
    for payload in (None, json.dumps({"t": {"t": 10, "i": 0, "p": {"k": [], "v": [], "s": 0}, "o": 0}, "f": 63, "m": []})):
        url = f"{MG}/_serverFn/{fid}" + (f"?payload={urllib.parse.quote(payload)}" if payload else "")
        c, t, h, dt, _ = get(url, {"Accept": "application/json", "x-tsr-serverFn": "true"}, timeout=40)
        log(f"[MG-CALL] GET {fid[:12]} payload={'yes' if payload else 'no'}: {c} {dt:.1f}s ct={h.get('Content-Type')} :: {t[:700]}")

# ---------- B: FirstCry ----------
for p in ("/.well-known/assetlinks.json", "/.well-known/apple-app-site-association", "/apple-app-site-association"):
    c, t, h, dt, fin = get("https://www.firstcry.com" + p, timeout=25)
    log(f"[FC-LINKS] {p}: {c} {dt:.1f}s ct={h.get('Content-Type')} :: {t[:1800]}")
for p in ("https://www.firstcry.com/cart", "https://www.firstcry.com/shoppingcart", "https://checkout.firstcry.com/pay",
          "https://www.firstcry.com/myshortlist", "https://www.firstcry.com/shortlist", "https://www.firstcry.com/mycart"):
    c, t, h, dt, fin = get(p, {"Accept": "text/html"}, timeout=25, ua=MUA)
    title = (re.search(r"<title>(.*?)</title>", t, re.S) or [None, ""])[1].strip()[:120]
    log(f"[FC-URL] {p}: {c} final={fin} title={title!r} len={len(t)}")

PID = "21497090"
c, page, h, dt, fin = get(f"https://www.firstcry.com/hot-wheels/x/{PID}/product-detail", {"Accept": "text/html"}, ua=MUA)
log(f"[FC-PDP] {c} {dt:.1f}s final={fin} len={len(page)}")
for pat in (r'(?i)buy\s*now|buynow|buy_now', r'(?i)add\s*to\s*cart|addtocart|add_to_cart', r'(?i)shortlist',
            r'(?i)coupon', r'(?i)best\s*offer|bestoffer|offerdetail|offer_code|offercode', r'(?i)checkout\.firstcry|/pay\b',
            r'(?i)intent://|firstcry://|fcapp|deeplink|app\.link|branch\.io|al:android|al:ios'):
    hits = ctx(page, pat, 3, 200)
    log(f"[FC-PDP] /{pat}/ x{len(re.findall(pat, page))}")
    for s in hits:
        log("      ", s)
scripts = list(dict.fromkeys(urljoin(fin, s) for s in re.findall(r'<script[^>]+src="([^"]+)"', page)))
log(f"[FC-JS] {len(scripts)} scripts: {scripts[:40]}")
for u in scripts[:45]:
    if not any(d in u for d in ("firstcry", "fcstatic", "cdn.fcglcdn", "fcglcdn")):
        continue
    c, t, h, dt, _ = get(u, timeout=25, ua=MUA)
    for pat in (r'checkout\.firstcry\.com[^"\'\s]{0,80}', r'(?i)buynow[^"\'\s]{0,40}|BuyNow\w*', r'(?i)addtocart\w*|AddToCart\w*',
                r'NO\^|\"pro\"|pro=', r'(?i)couponcode\w*|applycoupon\w*|ApplyCoupon\w*|bestcoupon\w*',
                r'(?i)intent://|firstcry://|fcapp://'):
        hits = ctx(t, pat, 2, 160)
        if hits:
            log(f"[FC-JS] {u.rsplit('/', 1)[-1][:60]} /{pat[:30]}/ x{len(re.findall(pat, t))}")
            for s in hits:
                log("      ", s)
log("done")
