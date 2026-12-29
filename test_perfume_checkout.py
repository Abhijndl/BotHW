#!/usr/bin/env python3
"""Perfume alerts: a one-tap Shopify checkout link for the one bottle on offer."""
import importlib.util, os, sys

os.environ["FLEXY_API"] = "http://127.0.0.1:9"      # never the real one

os.environ.update({"PERFUME_BOT_TOKEN": "", "TELEGRAM_BOT_TOKEN": "", "TELEGRAM_CHAT_ID": "",
                   "PERFUME_CODES": "scentoria.co.in=SCENT10, www.sniff.co.in=SNF5"})
SRC = sys.argv[1] if len(sys.argv) > 1 else "/home/claude/bothw/perfume.py"
spec = importlib.util.spec_from_file_location("pf", SRC)
pf = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pf)
fails = 0


def check(name, cond, extra=""):
    global fails
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  [{extra}]"))
    fails += 0 if cond else 1


W = {w["id"]: w for w in pf.WATCHES}
one = [{"id": 111, "title": "Default Title", "price": "1299.00", "available": True}]
p = {"id": 1, "title": "Amouage Reflection Man (partial, 70ml left)", "handle": "amouage-reflection-partial", "body_html": ""}
t = pf.alert_text(W["scentoria-partials"], "new", p, one)
check("Shopify partial: checkout link with the shop's code",
      "⚡ checkout: https://www.scentoria.co.in/cart/111:1?discount=SCENT10" in t, t)
t = pf.alert_text(W["sillage-decants"], "new", p, one)
check("shop without a code: plain checkout link", "⚡ checkout: https://www.sillageperfumes.in/cart/111:1" in t
      and "discount" not in t, t)
two = one + [{"id": 112, "title": "10ml", "price": "499.00", "available": True}]
t = pf.alert_text(W["sillage-decants"], "new", p, two)
check("two sizes on offer: no guessing, no checkout link", "checkout" not in t, t)
gone = [dict(one[0], available=False)]
t = pf.alert_text(W["sillage-decants"], "new", p, gone)
check("nothing available: no checkout link", "checkout" not in t, t)
pn = dict(p, url="https://www.whiffculture.com/products/x")
t = pf.alert_text(W["whiff-partials"], "new", pn, one)
check("Whiff Culture: checkout link on its own Shopify store",
      "⚡ checkout: https://0dzeak-1m.myshopify.com/cart/111:1" in t, t)
print("ALL PASS" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
