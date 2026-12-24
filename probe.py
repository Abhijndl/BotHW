#!/usr/bin/env python3
"""Whiff Culture: make one FlexyPe checkout link the way the bot would and open it on a phone-sized browser.
Nothing is filled in or paid. Session ids are masked in the log."""
import base64, json, re, subprocess, sys, time, urllib.request, urllib.error

SITE = "https://www.whiffculture.com"
SHOP = "https://0dzeak-1m.myshopify.com"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36")
SID = [""]
report = {}


def mask(t):
    t = str(t)
    return t.replace(SID[0], f"<sid {len(SID[0])} chars>") if SID[0] else t


def call(url, body=None, headers=None):
    req = urllib.request.Request(url, data=None if body is None else json.dumps(body).encode(),
                                 headers={"User-Agent": UA, "Accept": "application/json", **(headers or {})})
    t = time.time()
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            return r.status, r.read().decode("utf-8", "replace"), round(time.time() - t, 2), dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace"), round(time.time() - t, 2), dict(e.headers)


prods = json.loads(call(f"{SHOP}/collections/partial-sale/products.json?limit=250")[1])["products"]
stock = [(p, v) for p in prods for v in p["variants"] if v["available"]]
print("in stock", len(stock))
p, v = max(stock, key=lambda x: float(x[1]["price"]) if float(x[1]["price"]) < 1500 else 0)
print("item", p["handle"], v["id"], v["title"], v["price"], p.get("vendor"))
item = {"id": f"{p['handle']}-{v['id']}", "productId": f"gid://shopify/Product/{p['id']}", "name": p["title"],
        "brand": p.get("vendor") or "", "size": v["title"], "price": float(v["price"]), "quantity": 1,
        "slug": p["handle"], "shopifyVariantId": f"gid://shopify/ProductVariant/{v['id']}"}
code, body, took, hd = call(f"{SITE}/api/checkout", {"items": [item], "returnUrl": f"{SITE}/cart"},
                            {"Content-Type": "application/json", "Origin": SITE,
                             "Referer": f"{SITE}/products/{p['handle']}"})
try:
    d = json.loads(body)
except ValueError:
    d = {}
SID[0] = str(d.get("sessionId") or "")
print("POST /api/checkout", code, took, "s", mask(body)[:900])
print("  server", hd.get("server") or hd.get("Server"), "| cache", hd.get("cache-control") or hd.get("Cache-Control"))
if not SID[0]:
    sys.exit()

js = json.loads(call(f"{SHOP}/products/{p['handle']}.js")[1])
print("still in stock on the store after making it:", [(x["id"], x["available"]) for x in js["variants"]])

subprocess.run([sys.executable, "-m", "pip", "install", "-q", "playwright"], check=True)
from playwright.sync_api import sync_playwright


def look(tag, url, wait=14):
    calls = []
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="chrome")
        ctx = b.new_context(**pw.devices["Pixel 7"], locale="en-IN", timezone_id="Asia/Kolkata")
        pg = ctx.new_page()
        pg.on("response", lambda r: calls.append((r.status, r.request.method, r.url)) if re.search(
            r"flexype|/api/|cashfree|razorpay|phonepe|payu|easebuzz|snapmint", r.url) else None)
        bodies = []

        def keep(r):
            if "flexype" in r.url and "json" in (r.headers.get("content-type") or ""):
                try:
                    bodies.append((r.url, r.text()))
                except Exception:
                    pass
        pg.on("response", keep)
        t = time.time()
        try:
            pg.goto(url, wait_until="domcontentloaded", timeout=45000)
        except Exception as e:
            print(tag, "goto", type(e).__name__)
        pg.wait_for_timeout(wait * 1000)
        print(f"\n== {tag}: landed on {mask(pg.url)} after {time.time() - t:.0f} s")
        for f in pg.frames:
            if "flexype" in f.url:
                try:
                    print("  FlexyPe frame text:", re.sub(r"\s+", " ", mask(f.locator("body").inner_text(timeout=5000)))[:1500])
                except Exception as e:
                    print("  frame", type(e).__name__)
        for c in calls:
            if not re.search(r"\.(js|css|svg|png|webp|woff2?|jpg|ico|gif)(\?|$)", c[2]):
                print("  ", c[0], c[1], mask(c[2])[:170])
        for u, t in bodies[:8]:
            print("  BODY", mask(u)[:120], "=>", mask(t)[:1500])
        report[tag] = base64.b64encode(pg.screenshot(type="jpeg", quality=60)).decode()
        b.close()


look("product page with flx_s", f"{SITE}/products/{p['handle']}?flx_s={SID[0]}")
look("flexype page on its own", f"https://checkout.flexype.in/?session={SID[0]}")
json.dump(report, open("probe_report.json", "w"))
