#!/usr/bin/env python3
"""Probe #90: where Minifygram's data lives now (the old Supabase host stopped resolving on 5 Dec)."""
import base64, gzip, json, re, socket, time, urllib.error, urllib.request
from urllib.parse import urljoin

T0 = time.time()
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"


def log(*a):
    print(f"[{time.time() - T0:6.1f}s]", *a, flush=True)


def get(url, headers=None, timeout=25):
    h = {"User-Agent": UA, "Accept": "*/*", "Accept-Encoding": "gzip"}
    h.update(headers or {})
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=timeout) as r:
            b, hd, code, final = r.read(), dict(r.headers), r.status, r.geturl()
    except urllib.error.HTTPError as e:
        b, hd, code, final = e.read() or b"", dict(e.headers or {}), e.code, url
    except Exception as e:
        return 0, f"{type(e).__name__}: {e}", {}, url
    if "gzip" in (hd.get("Content-Encoding") or "").lower():
        try:
            b = gzip.decompress(b)
        except Exception:
            pass
    return code, b.decode("utf-8", "replace"), hd, final


def jwt_payload(t):
    try:
        p = t.split(".")[1]
        return json.loads(base64.urlsafe_b64decode(p + "=" * (-len(p) % 4)))
    except Exception:
        return None


for host in ("seoqlgtbygddyehugjwv.supabase.co", "minifygram.com", "www.minifygram.com"):
    try:
        log("[DNS]", host, socket.gethostbyname_ex(host)[2])
    except Exception as e:
        log("[DNS]", host, "FAILED", e)

code, html, hd, final = get("https://minifygram.com/")
log(f"[HOME] {code} final={final} len={len(html)} server={hd.get('Server')} powered={hd.get('X-Powered-By')}")
log("[HOME] head:", re.sub(r"\s+", " ", html[:800]))
assets = sorted(set(urljoin(final, a) for a in re.findall(r'(?:src|href)="([^"]+\.(?:js|mjs))"', html)))
log(f"[HOME] {len(assets)} js assets:", assets[:20])
texts = [("home", html)]
for a in assets[:25]:
    c, t, _, _ = get(a)
    texts.append((a, t))
    # follow dynamic imports one level
    for m in re.findall(r'["\'](/assets/[^"\']+\.js)["\']', t)[:15]:
        u = urljoin(final, m)
        if u not in assets:
            c2, t2, _, _ = get(u)
            texts.append((u, t2))
hosts, keys, apis = set(), set(), set()
for src, t in texts:
    hosts |= set(re.findall(r'https://[a-z0-9]{20}\.supabase\.co', t))
    hosts |= set(re.findall(r'https://[a-z0-9.\-]+\.supabase\.(?:co|in|net)', t))
    for m in re.findall(r'(eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{20,}\.[A-Za-z0-9_\-]{20,})', t):
        keys.add(m)
    apis |= set(re.findall(r'https://(?:api|backend|data|db)\.[a-z0-9.\-]+', t))
    apis |= set(u for u in re.findall(r'https://[a-z0-9.\-]+/(?:rest/v1|functions/v1|graphql|api/v\d)', t))
log("[FOUND] supabase hosts:", sorted(hosts))
log("[FOUND] api-ish:", sorted(apis)[:20])
for k in keys:
    log("[FOUND] jwt:", k[:24] + "...", jwt_payload(k))
for h in sorted(hosts):
    for k in [k for k in keys if (jwt_payload(k) or {}).get("role") == "anon"][:2]:
        q = (f"{h}/rest/v1/products?select=id,slug,name,brand,category,price_inr,is_active,"
             f"product_skus!product_skus_product_id_fkey(available)&limit=3")
        c, t, hd2, _ = get(q, {"apikey": k, "Authorization": f"Bearer {k}", "Accept": "application/json"})
        log(f"[TRY] {h} key ref={(jwt_payload(k) or {}).get('ref')}: {c} :: {t[:600]}")
log("done")
