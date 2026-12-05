#!/usr/bin/env python3
"""Probe #96: do the Shopify perfume stores accept one-tap cart links (/cart/<variant>:1)?"""
import gzip, json, time, urllib.error, urllib.request

T0 = time.time()
UA = "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"
SITES = ["https://www.scentoria.co.in", "https://www.scentira.in", "https://www.sillageperfumes.in", "https://sniff.co.in",
         "https://www.fragranceheaven.in"]


def log(*a):
    print(f"[{time.time() - T0:6.1f}s]", *a, flush=True)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


op = urllib.request.build_opener(NoRedirect)


def get(url, follow=True, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*", "Accept-Encoding": "gzip"})
    try:
        r = (urllib.request.urlopen if follow else op.open)(req, timeout=timeout)
        b, h, c, fin = r.read(), dict(r.headers), r.status, r.geturl()
    except urllib.error.HTTPError as e:
        b, h, c, fin = e.read() or b"", dict(e.headers or {}), e.code, url
    except Exception as e:
        return 0, f"{type(e).__name__}: {e}", {}, url
    if "gzip" in (h.get("Content-Encoding") or "").lower():
        try:
            b = gzip.decompress(b)
        except Exception:
            pass
    return c, b.decode("utf-8", "replace"), h, fin


for s in SITES:
    c, t, h, fin = get(s + "/products.json?limit=30")
    if c != 200:
        log(f"[{s}] products.json {c} {t[:120]}")
        continue
    ps = json.loads(t).get("products") or []
    v = next((v for p in ps for v in p.get("variants") or [] if v.get("available")), None)
    if not v:
        log(f"[{s}] no available variant in first 30")
        continue
    c, t, h, fin = get(f"{s}/cart/{v['id']}:1", follow=False)
    log(f"[{s}] /cart/{v['id']}:1 -> {c} Location={h.get('Location') or h.get('location')}")
    c2, t2, h2, fin2 = get(f"{s}/cart/{v['id']}:1?discount=TESTCODE")
    title = t2[t2.find("<title>") + 7:t2.find("</title>")][:100] if "<title>" in t2 else ""
    hints = [k for k in ("gokwik", "shiprocket", "fastrr", "razorpay", "magic checkout", "simpl", "zecpe", "breeze")
             if k in t2.lower()]
    log(f"   followed -> {c2} final={fin2[:160]} title={title!r} 3rd-party checkout hints={hints}")
log("done")
