#!/usr/bin/env python3
"""Probe #104: Ford GT40 25052763 right now (desktop page, fixed cart format) - page stock, cart answer for 248001 and other pincodes."""
import json, re, time, urllib.error, urllib.request, uuid, gzip

T0 = time.time()
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
PIDS = ["25052763", "25045679", "25052396"]


def log(*a):
    print(f"[{time.time() - T0:6.1f}s]", *a, flush=True)


def req(url, data=None, headers=None, timeout=30):
    h = {"User-Agent": UA, "Accept": "*/*", "Accept-Encoding": "gzip"}
    h.update(headers or {})
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=h, method="POST" if data else "GET"),
                                    timeout=timeout) as r:
            b, c = r.read(), r.status
            enc = r.headers.get("Content-Encoding") or ""
    except urllib.error.HTTPError as e:
        b, c, enc = e.read() or b"", e.code, e.headers.get("Content-Encoding") or ""
    except Exception as e:
        return 0, f"{type(e).__name__}: {e}"
    if "gzip" in enc:
        try:
            b = gzip.decompress(b)
        except Exception:
            pass
    return c, b.decode("utf-8", "replace")


def json_after(text, pat):
    m = re.search(pat, text)
    if not m:
        return None
    try:
        return json.JSONDecoder().raw_decode(text, m.end() - 1)[0]
    except Exception:
        return None


for pid in PIDS[:1]:
    for i in range(2):
        c, t = req(f"https://www.firstcry.com/hot-wheels/x/{pid}/product-detail?fresh={int(time.time() * 1000) % 10**9}",
                   headers={"Accept": "text/html", "Cache-Control": "no-cache", "Pragma": "no-cache"})
        cur = json_after(t, r"CurrentProductDetailJSON\s*=\s*\{") or {}
        me = cur.get(pid) or {}
        log(f"[PAGE] {pid} try {i}: {c} CS={me.get('CS')} preorder={me.get('ispreorder')} notify={'Notify' in t} "
            f"addtocart={len(re.findall('(?i)add to cart', t))} members={len(cur)}")
        log("[PAGE] other fields:", {k: me.get(k) for k in list(me)[:40] if k not in ('pd', 'Desc', 'desc')})
        time.sleep(3)

hdr = {"Accept": "application/json, text/javascript, */*; q=0.01", "Content-Type": "application/json; charset=utf-8",
       "Origin": "https://checkout.firstcry.com", "Referer": "https://checkout.firstcry.com/pay",
       "fcdid": str(uuid.uuid4()), "fingerprint": uuid.uuid4().hex}
for pin in ("248001", "110001", "400001", "560001", "700001"):
    body = {"pro": "*".join(f"NO^{p}^1^0" for p in PIDS), "shipPin": pin, "SiteType": 0, "LC": 0, "CR": 0, "Coupons": "",
            "FC_AUTH": "", "ShipMobile": "", "ShipPhone": "", "PayBack": "", "State": "", "PaymentType": "", "LPO": False,
            "LSD": False, "CCA": "", "LT": "N", "UA": UA, "AddressType": "Home", "AssemblyMap": "", "ptype": "", "pvalue": "",
            "FitKidChildIdMap": "", "CouponCodeToCheck": "", "GiftCodeToCheck": "", "BuyerType": "", "CardPar": "",
            "RemoveFreeErr": "", "redesign": True, "caller": "", "Ageid": "", "bmsm": "", "SegmentIDs": "", "latlong": "",
            "segmentcookie": "", "cardref": "", "savedCardBankCode": "", "savedCardIssuingBank": "", "cardtoken": ""}
    c, t = req("https://CSC.fcappservices.in/ShoppingCart/ShoppingCart.svc/json/LoadCart", json.dumps(body).encode(), hdr)
    try:
        x = json.loads(t).get("LoadCartResult")
        while isinstance(x, str):
            x = json.loads(x)
        items = ((x or {}).get("pOrderSummary") or {}).get("PurchaseOrderItemList") or []
        for it in items:
            log(f"[CART {pin}] {it.get('ProductID')} stock={it.get('CurrentStock')} isv={it.get('IsServicable')} "
                f"wh={it.get('warehouseid')} tat={it.get('TAT')} edd={str(it.get('EDDate'))[:10]} st={it.get('StockType')} "
                f"msg={str(it.get('StockMessage') or it.get('Message') or it.get('ErrorMessage') or '')[:80]}")
        if items and pin == "248001":
            it = [i for i in items if str(i.get("ProductID")) == PIDS[0]]
            if it:
                log("[CART 248001] Ford all fields with values:",
                    {k: v for k, v in it[0].items() if v not in (None, "", 0, False, [], {}) and k not in ("ProductDesc",)})
    except Exception as e:
        log(f"[CART {pin}] {c} parse {e}: {t[:300]}")
log("done")
