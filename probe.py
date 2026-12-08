#!/usr/bin/env python3
"""Probe #97: Whiff Culture partial-bottles - which cached copies the site hands out, and what each says about KAAF."""
import email.utils, gzip, json, re, time, urllib.error, urllib.request

T0 = time.time()
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
SITE = "https://www.whiffculture.com"


def log(*a):
    print(f"[{time.time() - T0:6.1f}s]", *a, flush=True)


def get(url, headers=None, method="GET", timeout=20):
    h = {"User-Agent": UA, "Accept": "*/*", "Accept-Encoding": "gzip"}
    h.update(headers or {})
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=h, method=method), timeout=timeout) as r:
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


def made(h):
    try:
        return min(email.utils.parsedate_to_datetime(h.get("Date")).timestamp(), time.time() - int(h.get("Age") or 0))
    except Exception:
        return None


def products(body):
    i = body.find('"initialProducts":')
    if i < 0:
        body = "".join(json.loads(f'"{s}"') for s in re.findall(r'self\.__next_f\.push\(\[1,"((?:[^"\\]|\\.)*)"\]\)', body))
        i = body.find('"initialProducts":')
    if i < 0:
        return None
    arr, _ = json.JSONDecoder().raw_decode(body, i + len('"initialProducts":'))
    return arr


def kaaf_state(ps):
    out = []
    for p in ps or []:
        if isinstance(p, dict) and "kaaf" in str(p.get("name", "")).lower():
            vs = [(v.get("size"), v.get("inStock"), v.get("price")) for v in p.get("variants") or [] if isinstance(v, dict)]
            out.append((p.get("name"), p.get("slug"), vs))
    return out


def hdrs(h):
    return {k: h.get(k) for k in ("Date", "Age", "X-Vercel-Cache", "X-Vercel-Id", "Cache-Control", "X-Nextjs-Stale-Time",
                                   "X-Nextjs-Prerender", "Last-Modified", "ETag") if h.get(k)}


log("runner:", get("https://api.ipify.org")[1][:40])
url = f"{SITE}/collections/partial-bottles"
for i in range(14):
    for label, hd in (("RSC", {"RSC": "1", "Accept": "text/x-component"}), ("HTML", {"Accept": "text/html"})):
        c, t, h = get(url, hd)
        m = made(h)
        ps = products(t) if c == 200 else None
        log(f"[{label} {i}] {c} made={time.strftime('%H:%M:%S', time.gmtime(m)) if m else None} "
            f"age_s={int(time.time() - m) if m else None} n={len(ps) if ps else None} {hdrs(h)}")
        log(f"      kaaf: {kaaf_state(ps)}")
    time.sleep(4 if i < 6 else 15)

for slug in ("ahmed-al-maghribi-kaaf-partial",):
    for i in range(4):
        c, t, h = get(f"{SITE}/products/{slug}", {"RSC": "1", "Accept": "text/x-component"})
        stock = re.findall(r'"inStock":(true|false)', t)[:6]
        sold = len(re.findall(r'(?i)sold out', t))
        log(f"[PDP {i}] {c} made={made(h)} {hdrs(h)} inStock={stock} soldout_mentions={sold} len={len(t)}")
        for s in [t[max(0, m.start() - 200):m.end() + 200].replace("\n", " ") for m in re.finditer(r'"inStock"', t)][:2]:
            log("      ctx:", s)
        time.sleep(5)
log("done")
