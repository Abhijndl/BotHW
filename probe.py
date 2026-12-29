#!/usr/bin/env python3
"""The bot's id-only flexy_link live, then the link in Chrome with the US region lookup blocked. No order is placed."""
import re, subprocess, sys, time
import perfume_new as P
mask = lambda s: re.sub(r"[A-Za-z0-9_-]{20,}", "…", str(s))
w = next(x for x in P.WATCHES if x["id"] == "whiff-partials")
rows, why = P.fetch_live(w)
good = [p for p in rows if P.one_bottle(w, p, p["variants"])][:10]
gone = [p for p in rows if not P.available(p["variants"]) and len(p["variants"]) == 1][:5]
url = None
for p in good + gone:
    v, t = p["variants"][0], time.time()
    u, got = P.flexy_link(w, p, v)
    print("list in stock" if p in good else "list sold out", "|", p["title"], "| link", bool(u), "|", got, "| price", v["price"], f"| {time.time() - t:.1f}s")
    url = url or u
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "playwright"], check=True)
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    b = pw.chromium.launch(channel="chrome")
    for label, u in (("link", url), ("button", url.split("?")[0])):
        c = b.new_context(viewport={"width": 390, "height": 844}, locale="en-IN", timezone_id="Asia/Kolkata")
        c.route("**/browsing_context_suggestions.json*", lambda r: r.abort())
        pg = c.new_page()
        pg.on("framenavigated", lambda f: print("    nav", "main" if f == f.page.main_frame else "frame", mask(f.url)[:120]) if f == f.page.main_frame or "flexype" in f.url else None)
        pg.on("response", lambda r: print("    api", r.status, r.request.method, mask(r.url)[:120]) if "api.flexype" in r.url else None)
        r = pg.goto(u, wait_until="load", timeout=60000)
        print("==", label, r.status, pg.title()[:80])
        pg.wait_for_timeout(8000)
        if label == "button":
            try:
                pg.click("#wc-pdp-buy-now", timeout=8000)
            except Exception as e:
                print("  click", type(e).__name__)
        pg.wait_for_timeout(12000)
        for f in pg.frames:
            if "flexype" in f.url:
                try:
                    print("  frame", mask(f.url)[:110], "|", mask(f.inner_text("body", timeout=3000)[:400].replace("\n", " / ")))
                except Exception as e:
                    print("  frame", mask(f.url)[:110], type(e).__name__)
    b.close()
