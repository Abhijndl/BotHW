#!/usr/bin/env python3
"""Probe #107: is the Ferrari 308 GTS (25052440) really selling? Cart count and isv every 15 s,
page stock every 90 s, other pincodes once, the cart item's raw fields, and the Ford for reference."""
import gzip, json, re, time, urllib.request, uuid

T0 = time.time()
UA = "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"
FER, FORD = "25052440", "25052763"
RUN_S = 11 * 60


def log(*a):
    print(f"[{time.strftime('%H:%M:%S', time.gmtime(time.time() + 19800))} IST]", *a, flush=True)


def cart(pid, pin="248001", qty=1, raw=False):
    hdr = {"User-Agent": UA, "Accept": "application/json, text/javascript, */*; q=0.01", "Accept-Encoding": "gzip",
           "Content-Type": "application/json; charset=utf-8", "Origin": "https://checkout.firstcry.com",
           "Referer": "https://checkout.firstcry.com/pay", "fcdid": str(uuid.uuid4()), "fingerprint": uuid.uuid4().hex}
    body = {"pro": f"NO^{pid}^{qty}^0", "shipPin": pin, "SiteType": 0, "LC": 0, "CR": 0, "Coupons": "", "FC_AUTH": "",
            "LT": "N", "UA": UA, "AddressType": "Home", "redesign": True}
    req = urllib.request.Request("https://CSC.fcappservices.in/ShoppingCart/ShoppingCart.svc/json/LoadCart",
                                 data=json.dumps(body).encode(), headers=hdr, method="POST")
    with urllib.request.urlopen(req, timeout=30) as r:
        b = r.read()
        if "gzip" in (r.headers.get("Content-Encoding") or ""):
            b = gzip.decompress(b)
    x = json.loads(b).get("LoadCartResult")
    while isinstance(x, str):
        x = json.loads(x)
    items = ((x or {}).get("pOrderSummary") or {}).get("PurchaseOrderItemList") or []
    if raw:
        return x, items
    if not items:
        return None
    it = items[0]
    return (it.get("CurrentStock"), it.get("IsServicable"), str(it.get("warehouseid")), it.get("TAT"),
            str(it.get("EDDate"))[:10], it.get("Quantity"))


try:
    from curl_cffi import requests as cr
except Exception:
    cr = None


def page(pid):
    url = f"https://www.firstcry.com/hot-wheels/x/{pid}/product-detail?fresh={int(time.time() * 1000) % 1_000_000_000}"
    r = cr.get(url, impersonate="chrome124", timeout=30,
               headers={"Cache-Control": "no-cache", "Pragma": "no-cache", "Accept-Language": "en-IN,en;q=0.9"})
    if r.status_code != 200:
        return f"http {r.status_code}"
    m = re.search(r"CurrentProductDetailJSON\s*=\s*\{", r.text)
    if not m:
        return "no json"
    seg = r.text[m.end() - 1:m.end() + 400000]
    k = seg.find(f'"{pid}"')
    if k < 0:
        return "pid not on page"
    blk = seg[k:k + 4000]
    cs = re.search(r'"CS"\s*:\s*"?(-?\d+)', blk)
    pre = re.search(r'"ispreorder"\s*:\s*"?(\w+)', blk)
    return f"CS={cs.group(1) if cs else '?'} pre={pre.group(1) if pre else '?'}"


# the cart item's raw fields (looking for max qty / reservation fields)
try:
    x, items = cart(FER, raw=True)
    if items:
        it = items[0]
        keep = {k: v for k, v in it.items() if not isinstance(v, (list, dict)) and len(str(v)) < 80}
        log("[RAW item]", json.dumps(keep)[:3000])
    s = (x or {}).get("pOrderSummary") or {}
    log("[RAW summary keys]", [k for k in s.keys()][:80])
    for q in (5, 20, 25):
        x2, it2 = cart(FER, qty=q, raw=True)
        i2 = it2[0] if it2 else {}
        msgs = {k: v for k, v in i2.items() if re.search(r"(?i)qty|quant|max|limit|msg|error|stock", k)
                and not isinstance(v, (list, dict))}
        log(f"[QTY {q}]", json.dumps(msgs)[:600])
except Exception as e:
    log("[RAW] failed", e)

# other pincodes once
for pin in ("110001", "400001", "560001", "700001", "600001", "500001", "302001", "160017"):
    try:
        log(f"[PIN {pin}]", cart(FER, pin))
    except Exception as e:
        log(f"[PIN {pin}] failed", e)
    time.sleep(0.5)

try:
    log("[FORD 248001]", cart(FORD), "page", page(FORD) if cr else "-")
except Exception as e:
    log("[FORD] failed", e)

# the Ferrari over time
last_c, last_p, next_p = None, None, 0
while time.time() - T0 < RUN_S:
    try:
        c = cart(FER)
        if c != last_c:
            log("[FER cart] n,isv,wh,tat,edd,qty =", c)
            last_c = c
    except Exception as e:
        log("[FER cart] failed", e)
    if cr and time.time() >= next_p:
        try:
            p = page(FER)
            if p != last_p:
                log("[FER page]", p)
                last_p = p
        except Exception as e:
            log("[FER page] failed", e)
        next_p = time.time() + 90
    time.sleep(15)
log("done; last cart", last_c, "last page", last_p)
