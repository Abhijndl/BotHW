#!/usr/bin/env python3
"""Probe #111: Porsche 911 GT3 RS Cyan (25045656) and McLaren F1 Royal Blue (25045642) posted by Max Diecast
at 13:08/13:09 on 11 Dec; the bot saw 'not in cart' for 248001. Cart by pincode, page, Favourites."""
import gzip, json, re, time, urllib.request, uuid
from curl_cffi import requests as cr

UA = "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"
CARS = {"25045656": "Porsche911GT3RS", "25045642": "McLarenF1"}
S = cr.Session(impersonate="chrome124")


def log(*a):
    print(f"[{time.strftime('%H:%M:%S', time.gmtime(time.time() + 19800))} IST]", *a, flush=True)


def cart(pid, pin):
    hdr = {"User-Agent": UA, "Accept": "application/json", "Accept-Encoding": "gzip",
           "Content-Type": "application/json; charset=utf-8", "Origin": "https://checkout.firstcry.com",
           "Referer": "https://checkout.firstcry.com/pay", "fcdid": str(uuid.uuid4()), "fingerprint": uuid.uuid4().hex}
    body = {"pro": f"NO^{pid}^1^0", "shipPin": pin, "SiteType": 0, "LC": 0, "CR": 0, "Coupons": "", "FC_AUTH": "",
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
    it = (((x or {}).get("pOrderSummary") or {}).get("PurchaseOrderItemList") or [{}])[0]
    return (it.get("CurrentStock"), it.get("IsServicable"), it.get("warehouseid"), it.get("TAT"),
            str(it.get("EDDate"))[:10], it.get("NoOfPinCodeToCheck"))


def json_after(txt, pat):
    m = re.search(pat, txt)
    if not m:
        return None
    i = txt.find("{", m.end() - 1)
    depth, ins, esc = 0, False, False
    for j in range(i, min(len(txt), i + 3_000_000)):
        c = txt[j]
        if ins:
            if esc: esc = False
            elif c == "\\": esc = True
            elif c == '"': ins = False
        elif c == '"': ins = True
        elif c == "{": depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                try: return json.loads(txt[i:j + 1])
                except Exception: return None
    return None


for rnd in range(2):
    for pid, nm in CARS.items():
        for pin in ("248001", "110001", "400001", "560001", "411001", "700001"):
            try:
                log(f"[{nm} cart {pin}]", cart(pid, pin))
            except Exception as e:
                log(f"[{nm} cart {pin}] failed", e)
        try:
            r = S.get(f"https://www.firstcry.com/hot-wheels/x/{pid}/product-detail?fresh={int(time.time()*1000) % 10**9}", timeout=30)
            e = (json_after(r.text, r"CurrentProductDetailJSON\s*=\s*\{") or {}).get(pid) or {}
            log(f"[{nm} page] http {r.status_code} CS={e.get('CS')!r}")
        except Exception as ex:
            log(f"[{nm} page] failed {ex}")
    try:
        r = S.post("https://www.firstcry.com/api/product/info/ShowMyRecentShortList", data=json.dumps({"productID": ",".join(CARS)}),
                   headers={"Content-Type": "application/json; charset=utf-8", "X-Requested-With": "XMLHttpRequest",
                            "Origin": "https://www.firstcry.com", "Referer": "https://www.firstcry.com/myshortlist"}, timeout=30)
        rows = json.loads((r.json() or {}).get("ShowMyRecentShortList") or "[]")
        log("[Favourites]", [(x.get("PId"), x.get("CrntStock"), x.get("Disc")) for x in rows])
    except Exception as ex:
        log("[Favourites] failed", ex)
    time.sleep(20)
log("done")
