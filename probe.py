#!/usr/bin/env python3
"""Probe #108: the Dodge Challenger SRT (25052396) could be added to cart in the app at 22:12 while the bot saw
its page at 0. Read www and m. product pages fresh, the cart, and look for other stock sources on the page."""
import gzip, json, re, time, urllib.request, uuid

T0 = time.time()
UA = "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"
CARS = {"25052396": "Dodge", "25052440": "Ferrari", "25045673": "Porsche908"}


def log(*a):
    print(f"[{time.strftime('%H:%M:%S', time.gmtime(time.time() + 19800))} IST]", *a, flush=True)


def cart(pid, pin="248001"):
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
    return it.get("CurrentStock"), it.get("IsServicable"), it.get("warehouseid"), it.get("TAT")


from curl_cffi import requests as cr


def page(pid, host="www", extra=""):
    url = f"https://{host}.firstcry.com/hot-wheels/x/{pid}/product-detail?fresh={int(time.time() * 1000) % 1_000_000_000}{extra}"
    r = cr.get(url, impersonate="chrome124", timeout=30,
               headers={"Cache-Control": "no-cache", "Pragma": "no-cache", "Accept-Language": "en-IN,en;q=0.9"})
    t = r.text
    out = {"http": r.status_code, "len": len(t), "final": str(r.url)[:90]}
    m = re.search(r"CurrentProductDetailJSON\s*=\s*\{", t)
    if m:
        seg = t[m.end() - 1:m.end() + 400000]
        k = seg.find(f'"{pid}"')
        blk = seg[k:k + 3000] if k >= 0 else ""
        for key in ("CS", "ispreorder", "IsNotifyMe", "isnotify", "OOS", "stk", "st"):
            mm = re.search(rf'"{key}"\s*:\s*"?([^",}}]*)', blk)
            if mm:
                out[key] = mm.group(1)
    out["addtocart_btn"] = len(re.findall(r"(?i)add\s*to\s*cart", t))
    out["notifyme"] = len(re.findall(r"(?i)notify\s*me", t))
    return out, t


hosts = set()
for pid, nm in CARS.items():
    try:
        log(f"[{nm} cart]", cart(pid))
    except Exception as e:
        log(f"[{nm} cart] failed", e)
    for host in ("www", "m"):
        try:
            o, t = page(pid, host)
            log(f"[{nm} {host} page]", o)
            if nm == "Dodge":
                hosts.update(re.findall(r"https?://([a-z0-9.-]*(?:fcappservices|firstcry)[a-z0-9.-]*)/", t))
                for pat in (r"[^\"'\s]{0,60}(?:stock|Stock)[^\"'\s]{0,40}\.svc[^\"'\s]{0,60}",
                            r"[^\"'\s]{0,80}fcappservices[^\"'\s]{0,80}", r"[^\"'\s]{0,60}/svcs/[^\"'\s]{0,80}"):
                    for mm in sorted(set(re.findall(pat, t)))[:12]:
                        log(f"   [{host} ref]", mm[:200])
        except Exception as e:
            log(f"[{nm} {host} page] failed", e)
log("[hosts on Dodge pages]", sorted(hosts)[:40])
log("done")
