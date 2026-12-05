#!/usr/bin/env python3
"""Probe #92: Minifygram's new (TanStack Start) pages - what data they carry and which server functions exist."""
import gzip, html as H, json, re, time, urllib.error, urllib.request
from urllib.parse import urljoin

T0 = time.time()
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
B = "https://minifygram.com"


def log(*a):
    print(f"[{time.time() - T0:6.1f}s]", *a, flush=True)


def get(url, headers=None, timeout=60, data=None, method=None):
    h = {"User-Agent": UA, "Accept": "*/*", "Accept-Encoding": "gzip"}
    h.update(headers or {})
    t = time.time()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=h, data=data, method=method), timeout=timeout) as r:
            b, hd, code = r.read(), dict(r.headers), r.status
    except urllib.error.HTTPError as e:
        b, hd, code = e.read() or b"", dict(e.headers or {}), e.code
    except Exception as e:
        return 0, f"{type(e).__name__}: {e}", {}, time.time() - t
    if "gzip" in (hd.get("Content-Encoding") or "").lower():
        try:
            b = gzip.decompress(b)
        except Exception:
            pass
    return code, b.decode("utf-8", "replace"), hd, time.time() - t


def text_of(page):
    page = re.sub(r"(?s)<script.*?</script>|<style.*?</style>", " ", page)
    return re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", page))).strip()


for path in ("/robots.txt", "/sitemap.xml"):
    c, t, h, dt = get(B + path, timeout=30)
    log(f"[{path}] {c} {dt:.1f}s len={len(t)} :: {t[:1500]}")

c, t, h, dt = get(B + "/category/diecast", {"Accept": "text/html"})
log(f"[CAT] {c} {dt:.1f}s len={len(t)} cache={h.get('Cache-Control')} cf={h.get('CF-Cache-Status')}")
log("[CAT] text:", text_of(t)[:2500])
for m in re.finditer(r"<script[^>]*>(.*?)</script>", t, re.S):
    body = m.group(1)
    if "$_TSR" in body or "__TSR" in body:
        log("[CAT] TSR script:", body[:3000].replace("\n", " "))
log("[CAT] product links:", sorted(set(re.findall(r'href="(/product/[^"]+)"', t)))[:40])

c, home, h, dt = get(B + "/", {"Accept": "text/html"})
log("[HOME] text:", text_of(home)[:1500])
log("[HOME] product links:", sorted(set(re.findall(r'href="(/[a-z\-]+/[^"]+)"', home)))[:60])

assets = sorted(set(urljoin(B, a) for a in re.findall(r'(?:src|href)="([^"]+\.js)"', home + t)))
js = {}
q = list(assets)
while q and len(js) < 150:
    u = q.pop(0)
    if u in js:
        continue
    cc, tt, _, _ = get(u, timeout=30)
    js[u] = tt
    for m in re.findall(r'["\'`](?:\./|/assets/)([A-Za-z0-9_.\-]+\.js)["\'`]', tt):
        v = urljoin(B + "/assets/", m)
        if v not in js and v not in q:
            q.append(v)
log(f"[JS] {len(js)} files")
fn_ids = {}
for u, tt in js.items():
    for m in re.finditer(r'\bur\(\s*"([^"]{6,400})"\s*\)', tt):
        ctx = tt[max(0, m.start() - 160):m.end() + 60].replace("\n", " ")
        fn_ids.setdefault(m.group(1), (u.rsplit("/", 1)[-1], ctx))
    for m in re.finditer(r'/_serverFn/([A-Za-z0-9_\-=%.]{6,400})', tt):
        fn_ids.setdefault(m.group(1), (u.rsplit("/", 1)[-1], tt[max(0, m.start() - 120):m.end() + 40]))
log(f"[FN] {len(fn_ids)} server function ids")
for k, (f, ctx) in list(fn_ids.items())[:60]:
    log(f"[FN] {f}: {k[:200]}")
    log("      ctx:", ctx[:400])
for u, tt in js.items():
    for pat in (r'stock_qty|in_stock|out_of_stock|available_qty|is_available|inventory', r'createServerFn|functionId'):
        hits = [tt[max(0, m.start() - 120):m.end() + 120].replace("\n", " ") for m in re.finditer(pat, tt)][:2]
        for hh in hits:
            log(f"[GREP] {u.rsplit('/', 1)[-1]} /{pat[:20]}/ :: {hh}")

c, t, h, dt = get(B + "/product/hw-mainline-4-card-display-stand", {"Accept": "text/html"}, timeout=90)
log(f"[PROD] {c} {dt:.1f}s len={len(t)} :: {text_of(t)[:1500] if c else t}")
log("done")
