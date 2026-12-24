#!/usr/bin/env python3
"""Whiff Culture: fewest fields a FlexyPe link needs, what it holds, how it looks on a phone, a dead link,
and what Shopify's own checkout offers. Nothing is filled in or paid. Session ids are masked in the log."""
import base64, json, re, subprocess, sys, time, urllib.request, urllib.error, uuid

SITE = "https://www.whiffculture.com"
SHOP = "https://0dzeak-1m.myshopify.com"
FX = "https://api.flexype.in"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36")
SID = [""]
report = {}


def mask(t):
    t = str(t)
    return t.replace(SID[0], "<sid>") if SID[0] else t


def call(url, body=None, headers=None):
    req = urllib.request.Request(url, data=None if body is None else json.dumps(body).encode(),
                                 headers={"User-Agent": UA, "Accept": "application/json", **(headers or {})})
    t = time.time()
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            return r.status, r.read().decode("utf-8", "replace"), round(time.time() - t, 2)
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace"), round(time.time() - t, 2)


prods = json.loads(call(f"{SHOP}/collections/partial-sale/products.json?limit=250")[1])["products"]
stock = [(p, v) for p in prods for v in p["variants"] if v["available"]]
p, v = max(stock, key=lambda x: float(x[1]["price"]) if float(x[1]["price"]) < 1500 else 0)
print("item", p["handle"], v["id"], v["title"], v["price"])
item = {"slug": p["handle"], "name": p["title"], "size": v["title"], "price": float(v["price"]), "quantity": 1,
        "shopifyVariantId": f"gid://shopify/ProductVariant/{v['id']}"}
code, body, took = call(f"{SITE}/api/checkout", {"items": [item], "returnUrl": f"{SITE}/cart"},
                        {"Content-Type": "application/json"})
d = json.loads(body) if body.startswith("{") else {}
SID[0] = str(d.get("sessionId") or "")
print("fewest fields:", code, took, "s", mask(body)[:400])
if not SID[0]:
    sys.exit()
code, body, took = call(f"{FX}/v1/public/session/{SID[0]}?source=CHECKOUT")
print("\nSESSION", code, took, "s", len(body))
s = json.loads(body)["data"]
s2 = {k: v for k, v in s.items() if k not in ("add_ons", "items", "coupon_data")}
print(mask(json.dumps(s2))[:3500])
print("ITEM", mask(json.dumps(s["items"]))[:900])
code, body, took = call(f"{FX}/v2/public/checkout/config?session_id={SID[0]}")
c = json.loads(body)["data"]
cfg = c.get("config") or {}
print("\nCONFIG keys", sorted(c), "| config keys", sorted(cfg))
print("payment bits:", json.dumps({k: cfg[k] for k in cfg if re.search("pay|gateway|cod|method|strategy", k)})[:1500])
print("rest:", json.dumps({k: c[k] for k in c if k != "config"})[:1500])
dead = str(uuid.uuid4())
print("\nUNKNOWN SESSION", call(f"{FX}/v1/public/session/{dead}?source=CHECKOUT")[:2])

subprocess.run([sys.executable, "-m", "pip", "install", "-q", "playwright"], check=True)
from playwright.sync_api import sync_playwright

PHONE = dict(viewport={"width": 412, "height": 839}, device_scale_factor=1, is_mobile=True, has_touch=True,
             locale="en-IN", timezone_id="Asia/Kolkata",
             user_agent="Mozilla/5.0 (Linux; Android 14; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) "
                        "Chrome/130.0.0.0 Mobile Safari/537.36")


def look(tag, url, wait=12, full=False, text=None):
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="chrome")
        pg = b.new_context(**PHONE).new_page()
        try:
            pg.goto(url, wait_until="domcontentloaded", timeout=45000)
        except Exception as e:
            print(tag, "goto", type(e).__name__)
        pg.wait_for_timeout(wait * 1000)
        print(f"\n== {tag}: landed on {re.sub(r'(checkouts/cn/)[^/?]+', r'\\1…', mask(pg.url))[:140]}")
        for f in pg.frames:
            if "checkout.flexype" in f.url:
                box = f.frame_element().bounding_box() if f.parent_frame else None
                print("  FlexyPe box", box, "| text:",
                      re.sub(r"\s+", " ", mask(f.locator("body").inner_text(timeout=5000)))[:500])
        if text:
            t = re.sub(r"[ \t]+", " ", pg.locator("body").inner_text(timeout=8000))
            print("  page text:", t[:text])
        report[tag] = base64.b64encode(pg.screenshot(type="jpeg", quality=70, full_page=full)).decode()
        b.close()


look("flx_s link", f"{SITE}/products/{p['handle']}?flx_s={SID[0]}")
look("dead link", f"{SITE}/products/{p['handle']}?flx_s={dead}")
look("shopify checkout", f"{SHOP}/cart/{v['id']}:1", wait=10, full=True, text=3500)
json.dump(report, open("probe_report.json", "w"))
