#!/usr/bin/env python3
"""FlexyPe session from ids alone (no cart requests to Whiff), and what the link does in Chrome. No order is placed."""
import json, re, subprocess, sys, time
import perfume_new as P
mask = lambda s: re.sub(r"[A-Za-z0-9_-]{20,}", "…", str(s))
w = next(x for x in P.WATCHES if x["id"] == "whiff-partials")
rows, why = P.fetch_live(w)
p = next(p for p in rows if P.one_bottle(w, p, p["variants"]))
gone = next(p for p in rows if not P.available(p["variants"]) and len(p["variants"]) == 1)


def make(p, extra):
    v = p["variants"][0]
    t = time.time()
    c, d = P.post_json(f"{P.FLEXY_API}/v1/public/session", {"data": {"shop_domain": "0dzeak-1m.myshopify.com",
        "items": [{"variant_id": v["id"], "quantity": 1, **extra}], "country_code": "IN", "attributes": {}, "note": "",
        "redirect_url": f"{w['site']}/products/{p['handle']}"}})
    sid = (d.get("data") or {}).get("session_id") if isinstance(d.get("data"), dict) else None
    s = {}
    if sid:
        s = ((P.read_json(f"{P.FLEXY_API}/v1/public/session/{sid}?source=CHECKOUT")[0]) or {}).get("data") or {}
    print("  ", c, bool(sid), f"{time.time() - t:.1f}s", "" if sid else mask(json.dumps(d))[:250], "payable", (s.get("pricing") or {}).get("total_payable"),
          "items", [(str(x.get("variant_id")) == str(v["id"]), x.get("title"), x.get("out_of_stock")) for x in s.get("items") or []])
    return sid


sid = None
for label, q in (("in stock", p), ("sold out", gone)):
    for extra in ({}, {"id": q["variants"][0]["id"], "price": int(float(q["variants"][0]["price"]) * 100), "title": q["title"]}):
        print(label, "fields", ["variant_id", "quantity", *extra])
        got = make(q, extra)
        sid = sid or (got if label == "in stock" else None)
        time.sleep(1)
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "playwright"], check=True)
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    b = pw.chromium.launch(channel="chrome")
    base = f"{w['site']}/products/{p['handle']}"
    for label, url in (("link", f"{base}?flx_s={sid}" if sid else None), ("button", base)):
        if not url:
            continue
        pg = b.new_context(viewport={"width": 390, "height": 844}, locale="en-IN").new_page()
        pg.on("console", lambda m: print("    console", m.type, mask(m.text)[:160]) if m.type == "error" else None)
        pg.on("response", lambda r: print("    api", r.status, r.request.method, mask(r.url)[:110]) if "flexype" in r.url and "/v" in r.url else None)
        r = pg.goto(url, wait_until="load", timeout=60000)
        print("==", label, r.status, pg.title()[:80])
        pg.wait_for_timeout(6000)
        if label == "button":
            try:
                pg.click("#wc-pdp-buy-now", timeout=8000)
            except Exception as e:
                print("  click", type(e).__name__)
        for i in range(3):
            pg.wait_for_timeout(4000)
        print("  ready", pg.evaluate("[window.flexypeCheckoutReady, window.flexypeCheckoutFailed, typeof window.openFlexyCheckout]"), "at", mask(pg.url)[:120])
        for f in pg.frames:
            if "flexype" in f.url:
                try:
                    print("  frame", mask(f.url)[:110], "|", mask(f.inner_text("body", timeout=3000)[:300].replace("\n", " / ")))
                except Exception as e:
                    print("  frame", mask(f.url)[:110], type(e).__name__)
    b.close()
