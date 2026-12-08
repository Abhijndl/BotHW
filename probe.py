#!/usr/bin/env python3
"""Probe #101: Whiff's live Shopify JSON - size and speed at the bot's pace; and whether a cart link works there."""
import gzip, json, time, urllib.error, urllib.request

T0 = time.time()
UA = "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"
SHOP = "https://0dzeak-1m.myshopify.com"


def log(*a):
    print(f"[{time.time() - T0:6.1f}s]", *a, flush=True)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


op = urllib.request.build_opener(NoRedirect)


def get(url, follow=True, timeout=25, accept="application/json"):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": accept, "Accept-Encoding": "gzip"})
    t = time.time()
    try:
        r = (urllib.request.urlopen if follow else op.open)(req, timeout=timeout)
        raw, h, c, fin = r.read(), dict(r.headers), r.status, r.geturl()
    except urllib.error.HTTPError as e:
        raw, h, c, fin = e.read() or b"", dict(e.headers or {}), e.code, url
    except Exception as e:
        return 0, f"{type(e).__name__}: {e}", {}, url, 0, time.time() - t
    n = len(raw)
    if "gzip" in (h.get("Content-Encoding") or "").lower():
        try:
            raw = gzip.decompress(raw)
        except Exception:
            pass
    return c, raw.decode("utf-8", "replace"), h, fin, n, time.time() - t


c, t, h, fin, n, dt = get(f"{SHOP}/collections/partial-sale/products.json?limit=250")
ps = json.loads(t).get("products") or []
log(f"[SIZE] partial-sale: {c} {len(ps)} products, {n} bytes on the wire, {len(t)} unpacked, {dt:.2f}s")
inn = [p for p in ps if any(v.get("available") for v in p["variants"])]
log("[SIZE] in stock now:", [p["handle"] for p in inn])
log("[SIZE] sample body_html:", (ps[0].get("body_html") or "")[:200])

codes = []
t1 = time.time()
while time.time() - t1 < 90:
    c, t, h, fin, n, dt = get(f"{SHOP}/collections/partial-sale/products.json?limit=250")
    codes.append(c)
    time.sleep(max(0, 2 - dt))
log(f"[PACE] {len(codes)} reads every ~2 s for 90 s: " + ", ".join(f"{k}x{codes.count(k)}" for k in sorted(set(codes))))

v = next((v for p in ps for v in p["variants"] if v.get("available")), None)
if v:
    c, t, h, fin, n, dt = get(f"{SHOP}/cart/{v['id']}:1", follow=False, accept="text/html")
    log(f"[CART] /cart/{v['id']}:1 -> {c} Location={h.get('Location') or h.get('location')}")
c, t, h, fin, n, dt = get(f"{SHOP}/", accept="text/html")
title = t[t.find("<title>") + 7:t.find("</title>")][:120] if "<title>" in t else ""
log(f"[HOME] {c} final={fin} title={title!r} password={'password' in fin}")
log("done")
