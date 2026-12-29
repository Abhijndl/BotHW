#!/usr/bin/env python3
"""The bot's new flexy_link on the live shop, then the link in a phone-sized Chrome. No order is placed."""
import re, subprocess, sys, time
import perfume_new as P
mask = lambda s: re.sub(r"[A-Za-z0-9_-]{20,}", "…", str(s))
w = next(x for x in P.WATCHES if x["id"] == "whiff-partials")
rows, why = P.fetch_live(w)
print("list", len(rows or []), why)
good = [p for p in rows if P.one_bottle(w, p, p["variants"])][:3]
gone = next(p for p in rows if not P.available(p["variants"]) and len(p["variants"]) == 1)
url = None
for p in good:
    v = P.one_bottle(w, p, p["variants"])
    t = time.time()
    u, got = P.flexy_link(w, p, v)
    print(p["title"], "| link", bool(u), "| total", got, "| price", v["price"], f"| {time.time() - t:.1f}s | guard says", P.stock_says(w, v))
    if u:
        url, name = u, p["title"]
    time.sleep(2)
print("sold out one:", gone["title"], P.flexy_link(w, gone, gone["variants"][0]), P.stock_says(w, gone["variants"][0]))
if url:
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "playwright"], check=True)
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="chrome")
        pg = b.new_context(viewport={"width": 390, "height": 844}, locale="en-IN").new_page()
        pg.goto(url, wait_until="domcontentloaded", timeout=60000)
        for i in range(6):
            pg.wait_for_timeout(4000)
            fr = [f for f in pg.frames if "flexype" in f.url]
            print(f"{4 * (i + 1)}s frames:", [mask(f.url)[:90] for f in fr])
            for f in fr:
                try:
                    tx = f.inner_text("body", timeout=3000)
                    print("   text:", mask(tx[:350].replace("\n", " / ")), "| has bottle:", name.lower() in tx.lower())
                except Exception as e:
                    print("   ", type(e).__name__)
        for f in pg.query_selector_all("iframe"):
            if "flexype" in (f.get_attribute("src") or ""):
                print("iframe visible", f.is_visible(), f.bounding_box())
        b.close()
