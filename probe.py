#!/usr/bin/env python3
"""Probe #105: does the BUYNOW coupon apply to Hot Wheels in FirstCry's cart (guest), and by how much?"""
import gzip, json, time, urllib.error, urllib.request, uuid

T0 = time.time()
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"


def log(*a):
    print(f"[{time.time() - T0:6.1f}s]", *a, flush=True)


def cart(pids, coupon):
    hdr = {"User-Agent": UA, "Accept": "application/json, text/javascript, */*; q=0.01", "Accept-Encoding": "gzip",
           "Content-Type": "application/json; charset=utf-8", "Origin": "https://checkout.firstcry.com",
           "Referer": "https://checkout.firstcry.com/pay", "fcdid": str(uuid.uuid4()), "fingerprint": uuid.uuid4().hex}
    body = {"pro": "*".join(f"NO^{p}^1^0" for p in pids), "shipPin": "248001", "SiteType": 0, "LC": 0, "CR": 0,
            "Coupons": coupon, "FC_AUTH": "", "ShipMobile": "", "ShipPhone": "", "PayBack": "", "State": "",
            "PaymentType": "", "LPO": False, "LSD": False, "CCA": "", "LT": "N", "UA": UA, "AddressType": "Home",
            "AssemblyMap": "", "ptype": "", "pvalue": "", "FitKidChildIdMap": "", "CouponCodeToCheck": coupon,
            "GiftCodeToCheck": "", "BuyerType": "", "CardPar": "", "RemoveFreeErr": "", "redesign": True, "caller": "",
            "Ageid": "", "bmsm": "", "SegmentIDs": "", "latlong": "", "segmentcookie": "", "cardref": "",
            "savedCardBankCode": "", "savedCardIssuingBank": "", "cardtoken": ""}
    req = urllib.request.Request("https://CSC.fcappservices.in/ShoppingCart/ShoppingCart.svc/json/LoadCart",
                                 data=json.dumps(body).encode(), headers=hdr, method="POST")
    with urllib.request.urlopen(req, timeout=30) as r:
        b = r.read()
        if "gzip" in (r.headers.get("Content-Encoding") or ""):
            b = gzip.decompress(b)
    x = json.loads(b).get("LoadCartResult")
    while isinstance(x, str):
        x = json.loads(x)
    return x


# in stock now for 248001 (from the bot's last run) + the two cars from the channel
PIDS = ["21497090", "25045679", "25052763", "25053199", "24473477"]
for coupon in ("", "BUYNOW"):
    try:
        x = cart(PIDS, coupon)
    except Exception as e:
        log(f"[{coupon or 'none'}] failed: {e}")
        continue
    s = (x or {}).get("pOrderSummary") or {}
    log(f"[{coupon or 'none'}] keys with coupon info:",
        {k: v for k, v in s.items() if any(w in k.lower() for w in ("coupon", "discount", "offer", "saving"))
         and v not in (None, "", 0, [], {}, False)})
    for it in s.get("PurchaseOrderItemList") or []:
        log(f"   {it.get('ProductID')} stock={it.get('CurrentStock')} price={it.get('ActualPrice')} total={it.get('TotalPrice')} "
            f"mrp={it.get('MRP')} disc%={it.get('DiscountInPer')} club={it.get('ClubPrice')} "
            f"coupon_disc={it.get('CouponDiscount') or it.get('CouponDiscountAmount')} brand={it.get('BrandID')} "
            f"excl={it.get('GlobalExclusionCouponFor')}")
    for c in (x or {}).get("Coupons") or s.get("Coupons") or []:
        log("   coupon:", json.dumps(c)[:600])
log("done")
