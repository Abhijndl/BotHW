#!/usr/bin/env python3
"""Probe #94: (A) Minifygram's new public catalog endpoint and its database client;
(B) what FirstCry's guest cart says about coupons/offers; FirstCry PDP offer API."""
import base64, gzip, json, re, time, urllib.error, urllib.parse, urllib.request, uuid

T0 = time.time()
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
MG = "https://minifygram.com"


def log(*a):
    print(f"[{time.time() - T0:6.1f}s]", *a, flush=True)


def get(url, headers=None, timeout=40, data=None, method=None):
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


def ctx(t, pat, n=3, w=300):
    return [t[max(0, m.start() - w):m.end() + w].replace("\n", " ") for m in list(re.finditer(pat, t))[:n]]


# ---------- A: Minifygram ----------
for i in range(3):
    c, t, h, dt = get(MG + "/api/public/catalog/active", {"Accept": "application/json"}, timeout=60)
    log(f"[MG-CAT] try {i + 1}: {c} {dt:.1f}s len={len(t)} ct={h.get('Content-Type')} cache={h.get('Cache-Control')} "
        f"cf={h.get('CF-Cache-Status')} age={h.get('Age')} date={h.get('Date')} etag={h.get('ETag')}")
    if c == 200:
        try:
            d = json.loads(t)
            ps = d.get("products") or []
            log(f"[MG-CAT] top keys={list(d)[:20]} products={len(ps)}")
            if ps:
                log("[MG-CAT] product keys:", sorted(ps[0].keys()))
                for p in ps[:3]:
                    log("[MG-CAT] sample:", json.dumps(p)[:1200])
                hw = [p for p in ps if re.search(r"hot\s*wheels|mattel", f"{p.get('brand')} {p.get('name')}", re.I)]
                log(f"[MG-CAT] hot wheels-ish: {len(hw)}; brands: {sorted(set(str(p.get('brand')) for p in ps))[:40]}")
                for p in hw[:5]:
                    log("[MG-CAT] hw:", json.dumps(p)[:900])
        except Exception as e:
            log("[MG-CAT] not json:", e, t[:500])
        break
    log("[MG-CAT] body:", t[:400])
    time.sleep(5)

c, home, _, _ = get(MG + "/", {"Accept": "text/html"})
m = re.search(r'src="(/assets/index-[^"]+\.js)"', home)
c, idx, _, _ = get(MG + m.group(1), timeout=60) if m else (0, "", {}, 0)
log(f"[MG-IDX] {m.group(1) if m else None} len={len(idx)}")
for pat in (r'createClient\(', r'rest/v1|auth/v1|realtime/v1|storage/v1', r'apikey', r'sb-[a-z0-9]+-auth', r'aE="[^"]{0,600}"|aE=`[^`]{0,600}`',
            r'/api/public/[a-z/_-]+', r'https://[a-z0-9.-]+\.(?:co|in|com|app|dev|cloud)/?(?!assets)'):
    hits = ctx(idx, pat, 4, 260)
    log(f"[MG-IDX] /{pat[:40]}/ x{len(re.findall(pat, idx))}")
    for s in hits:
        log("      ", s)
for mm in re.finditer(r'(eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{20,}\.[A-Za-z0-9_\-]{20,})', idx):
    k = mm.group(1)
    try:
        p = k.split(".")[1]
        log("[MG-IDX] jwt payload:", json.loads(base64.urlsafe_b64decode(p + "=" * (-len(p) % 4))))
    except Exception:
        pass
for mm in set(re.findall(r'https://[a-z0-9.-]+', idx)):
    if not any(x in mm for x in ("w3.org", "google", "react", "github", "schema.org", "minifygram.com/assets")):
        log("[MG-IDX] host:", mm)

# ---------- B: FirstCry guest cart: coupon / offer fields ----------
hdr = {"Accept": "application/json, text/javascript, */*; q=0.01", "Content-Type": "application/json; charset=utf-8",
       "Origin": "https://checkout.firstcry.com", "Referer": "https://checkout.firstcry.com/pay",
       "fcdid": str(uuid.uuid4()), "fingerprint": uuid.uuid4().hex}
for pid, coupon in (("21497090", ""), ("21497090", "FCGONEW5")):
    body = {"pro": f"NO^{pid}^1^0", "shipPin": "248001", "SiteType": 0, "LC": 0, "CR": 0, "Coupons": coupon, "FC_AUTH": "",
            "ShipMobile": "", "ShipPhone": "", "PayBack": "", "State": "", "PaymentType": "", "LPO": False, "LSD": False,
            "CCA": "", "LT": "N", "UA": UA, "AddressType": "Home", "AssemblyMap": "", "ptype": "", "pvalue": "",
            "FitKidChildIdMap": "", "CouponCodeToCheck": coupon, "GiftCodeToCheck": "", "BuyerType": "", "CardPar": "",
            "RemoveFreeErr": "", "redesign": True, "caller": "", "Ageid": "", "bmsm": "", "SegmentIDs": "", "latlong": "",
            "segmentcookie": "", "cardref": "", "savedCardBankCode": "", "savedCardIssuingBank": "", "cardtoken": ""}
    c, t, h, dt = get("https://CSC.fcappservices.in/ShoppingCart/ShoppingCart.svc/json/LoadCart", hdr, 30,
                      json.dumps(body).encode(), "POST")
    log(f"[FC-CART] pid={pid} coupon={coupon!r}: {c} {dt:.1f}s len={len(t)}")
    try:
        x = json.loads(t).get("LoadCartResult")
        while isinstance(x, str):
            x = json.loads(x)
        log("[FC-CART] top keys:", list(x)[:60] if isinstance(x, dict) else type(x))
        s = (x or {}).get("pOrderSummary") or {}
        log("[FC-CART] summary keys:", [k for k in s][:200])
        for k, v in s.items():
            if re.search(r"(?i)coupon|offer|discount|club|saving|promo|bank", k) and v not in (None, "", [], {}, 0, False):
                log(f"[FC-CART]   {k} = {json.dumps(v)[:700]}")
        for k, v in (x or {}).items():
            if k != "pOrderSummary" and re.search(r"(?i)coupon|offer|discount|club|promo", k) and v not in (None, "", [], {}):
                log(f"[FC-CART] top {k} = {json.dumps(v)[:700]}")
        it = (s.get("PurchaseOrderItemList") or [{}])[0]
        log("[FC-CART] item keys:", list(it)[:150])
        for k, v in it.items():
            if re.search(r"(?i)coupon|offer|discount|club|promo", k) and v not in (None, "", [], {}, 0, False):
                log(f"[FC-CART]   item {k} = {json.dumps(v)[:400]}")
    except Exception as e:
        log("[FC-CART] parse:", e, t[:400])

c, mj, _, _ = get("https://cdn.fcglcdn.com/brainbees/js/m1/json/main.js", timeout=60)
log(f"[FC-MAIN] len={len(mj)}")
for pat in (r'(?i)https?://[a-z0-9.]*fcappservices\.in/[A-Za-z0-9/_.\-]*', r'(?i)coupon[A-Za-z]*\b', r'(?i)offer[A-Za-z]*api|getoffer\w*|pdpoffer\w*|bestoffer\w*',
            r'(?i)addtocart\w*|AddToCart\w*|cartadd\w*|AddProductToCart\w*', r'(?i)shortlist\w*'):
    found = sorted(set(re.findall(pat, mj)))
    log(f"[FC-MAIN] /{pat[:40]}/ {len(found)}: {found[:40]}")
for s in ctx(mj, r'(?i)AddToCart\w*\(|addtocart\w*\(', 3, 400):
    log("[FC-MAIN] ctx:", s)
log("done")
