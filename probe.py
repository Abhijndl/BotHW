#!/usr/bin/env python3
"""Whiff Culture: does the bot's current Shopify checkout link also bring the free vial on a bigger order?"""
import json, re, subprocess, sys, urllib.request

SHOP = "https://0dzeak-1m.myshopify.com"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"
req = urllib.request.Request(f"{SHOP}/collections/testers/products.json?limit=250", headers={"User-Agent": UA})
prods = json.loads(urllib.request.urlopen(req, timeout=30).read())["products"]
pick = [(p["title"], v) for p in prods for v in p["variants"] if v["available"] and 5100 < float(v["price"]) < 9900][:3]
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "playwright"], check=True)
from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    b = pw.chromium.launch(channel="chrome")
    for title, v in pick:
        pg = b.new_context(viewport={"width": 1200, "height": 1400}, locale="en-IN", timezone_id="Asia/Kolkata").new_page()
        pg.goto(f"{SHOP}/cart/{v['id']}:1", wait_until="domcontentloaded", timeout=45000)
        pg.wait_for_timeout(9000)
        t = re.sub(r"\s+", " ", pg.locator("body").inner_text(timeout=8000))
        i = t.find("Order summary")
        print(f"\n{title} Rs {v['price']}\n  vial or gift mentioned: {bool(re.search(r'vial|free gift', t, re.I))}\n  summary: {t[i:i + 420]}")
        print("  payment choices:", re.findall(r"(Cashfree \([^)]*\)|Razorpay Secure \([^)]*\)|Cash on Delivery \(COD\))", t))
    b.close()
