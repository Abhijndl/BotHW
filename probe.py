#!/usr/bin/env python3
"""Probe #106: where Toy Deals India's FirstCry links lead (hop by hop), the checkout page's URL handling,
and the Ferrari 308 GTS (25052440) right now."""
import gzip, json, re, time, urllib.error, urllib.parse, urllib.request, uuid
from urllib.parse import urljoin

T0 = time.time()
UA = "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"


def log(*a):
    print(f"[{time.time() - T0:6.1f}s]", *a, flush=True)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


op = urllib.request.build_opener(NoRedirect)


def hop(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html,*/*", "Accept-Encoding": "gzip"})
    try:
        r = op.open(req, timeout=timeout)
        b, h, c = r.read(), dict(r.headers), r.status
    except urllib.error.HTTPError as e:
        b, h, c = e.read() or b"", dict(e.headers or {}), e.code
    except Exception as e:
        return 0, {}, f"{type(e).__name__}: {e}"
    if "gzip" in (h.get("Content-Encoding") or "").lower():
        try:
            b = gzip.decompress(b)
        except Exception:
            pass
    return c, h, b.decode("utf-8", "replace")


for short in ("https://bitli.in/umb47oM", "https://bitli.in/mVciEfm"):
    url = short
    for i in range(12):
        c, h, body = hop(url)
        loc = h.get("Location") or h.get("location")
        meta = re.search(r'(?i)<meta[^>]+http-equiv=["\']?refresh[^>]+url=([^"\'>]+)', body or "")
        js = re.search(r'(?:window\.)?location(?:\.href)?\s*=\s*["\']([^"\']+)["\']', body or "")
        log(f"[{short[-7:]} hop {i}] {c} {url[:300]}")
        nxt = loc or (meta.group(1) if meta else None) or (js.group(1) if js else None)
        if not nxt:
            log(f"   final page title: {(re.search(r'<title>(.*?)</title>', body or '', re.S) or [None, ''])[1].strip()[:120]!r}")
            break
        url = urljoin(url, nxt.strip())
    log(f"[{short[-7:]}] FINAL {url}")
    q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
    log(f"   query keys: {list(q)[:30]}")

# checkout page: does it read anything from its URL (pro / pid / product)?
c, h, page = hop("https://checkout.firstcry.com/pay")
log(f"[PAY] {c} len={len(page)}")
scripts = list(dict.fromkeys(urljoin("https://checkout.firstcry.com/pay", s) for s in re.findall(r'<script[^>]+src="([^"]+)"', page or "")))
log(f"[PAY] scripts: {scripts[:20]}")
for u in scripts[:20]:
    c2, h2, t = hop(u)
    if c2 != 200:
        continue
    for pat in (r'getParameterByName\(["\'][a-zA-Z_]+["\']\)', r'(?:location\.search|URLSearchParams)[^;]{0,120}',
                r'["\'](?:pro|pid|productid|addtocart|buynow)["\']\s*[:=]', r'(?i)setcookie\(["\'][A-Za-z_]*cart[A-Za-z_]*["\']|cookie[^;]{0,40}cart'):
        ms = list(re.finditer(pat, t))
        if ms:
            log(f"[PAY-JS] {u.rsplit('/', 1)[-1][:50]} /{pat[:40]}/ x{len(ms)}")
            for m in ms[:3]:
                log("      ", t[max(0, m.start() - 160):m.end() + 160].replace("\n", " "))

# the Ferrari 308 GTS right now: cart for 248001 and its page
hdr = {"User-Agent": UA, "Accept": "application/json, text/javascript, */*; q=0.01", "Accept-Encoding": "gzip",
       "Content-Type": "application/json; charset=utf-8", "Origin": "https://checkout.firstcry.com",
       "Referer": "https://checkout.firstcry.com/pay", "fcdid": str(uuid.uuid4()), "fingerprint": uuid.uuid4().hex}
body = {"pro": "NO^25052440^1^0", "shipPin": "248001", "SiteType": 0, "LC": 0, "CR": 0, "Coupons": "", "FC_AUTH": "",
        "LT": "N", "UA": UA, "AddressType": "Home", "redesign": True}
try:
    req = urllib.request.Request("https://CSC.fcappservices.in/ShoppingCart/ShoppingCart.svc/json/LoadCart",
                                 data=json.dumps(body).encode(), headers=hdr, method="POST")
    with urllib.request.urlopen(req, timeout=30) as r:
        b = r.read()
        if "gzip" in (r.headers.get("Content-Encoding") or ""):
            b = gzip.decompress(b)
    x = json.loads(b).get("LoadCartResult")
    while isinstance(x, str):
        x = json.loads(x)
    for it in ((x or {}).get("pOrderSummary") or {}).get("PurchaseOrderItemList") or []:
        log(f"[FERRARI cart] stock={it.get('CurrentStock')} wh={it.get('warehouseid')} tat={it.get('TAT')} "
            f"edd={str(it.get('EDDate'))[:10]} st={it.get('StockType')} isv={it.get('IsServicable')}")
except Exception as e:
    log("[FERRARI cart] failed", e)
log("done")
