#!/usr/bin/env python3
"""v18.14: KND's renamed shelves; a big batch bypasses cap/cooldown only after the cart itself said no."""
import importlib.util, os, sys, time

os.environ.update({"TELEGRAM_BOT_TOKEN": "T", "TELEGRAM_CHAT_ID": "111", "GITHUB_ACTIONS": "",
                   "CALLMEBOT_WA_PHONE": "", "CALLMEBOT_TG_USER": "", "TG_BUTTONS": "false",
                   "FC_MARQUES": "porsche,mazda,honda"})
spec = importlib.util.spec_from_file_location("B", sys.argv[1] if len(sys.argv) > 1 else "/home/claude/bothw/bot.py")
B = importlib.util.module_from_spec(spec)
spec.loader.exec_module(B)
B.SEEN_FILE = "/tmp/v1814_seen.json"

PASS = FAIL = 0


def check(name, cond, extra=""):
    global PASS, FAIL
    PASS, FAIL = (PASS + 1, FAIL) if cond else (PASS, FAIL + 1)
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  {extra}"))


def ago(m):
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(time.time() - m * 60))


# KND shelves (15 Dec probe: old paths 404, new ones 200)
urls = " ".join(B._KD_DEFAULT_URLS + B._KD_CHASE_LINE_URLS)
check("KND: Mini GT pre-orders read from /pre-order-mini-gt", "/pre-orders/pre-order-mini-gt" in urls, urls)
check("KND: old /pre-order-minigt gone", "/pre-orders/pre-order-minigt\"" not in urls and not urls.count("pre-order-minigt "), urls)
check("KND: Majorette shelves renamed", "/majorette/majorette-premium-cars" in urls and "/majorette/majorette-basic-cars" in urls
      and "/majorette/premium-cars" not in urls and "/majorette/basic-cars" not in urls, urls)
check("KND: pre-order Mini GT still tagged Box",
      B._kd_pack("/pre-orders/pre-order-mini-gt", "Porsche 911 GT3 R #77") == " [Box]",
      B._kd_pack("/pre-orders/pre-order-mini-gt", "Porsche 911 GT3 R #77"))

VER = B.FC_API_STOCK_VER
RX7 = "Hot Wheels Mazda RX-7 Die cast Toy car(NightSpeed Series) Bright Yellow"


def case(cart_said_no, last_min=1.5, alerts=(1.5,)):
    pid = "fc_1"
    prev = {"stock": "out_of_stock", "name": RX7, "source": "firstcry", "alerted_new": True, "auto_watch": True,
            "stock_ver": VER, "fc_trusted": True, "fc_cart": "y" if not cart_said_no else "n", "fc_gone": ago(1),
            "last_restock_alert": ago(last_min), "alert_log": [ago(m) for m in alerts]}
    if cart_said_no:
        prev["fc_cgone"] = ago(1)
    d = {"id": pid, "stock": "in_stock", "name": RX7, "source": "firstcry", "price": "₹165", "auto_watch": True,
         "stock_ver": VER, "fc_trusted": True, "fc_cart": "y", "fc_cart_n": 500, "fc_live": "ok", "fc_live_now": True}
    seen = {pid: prev, "_meta": {}}
    ch = B.compute_changes({pid: d}, seen)
    return ch["restocks"], seen


B.FC_BIG_ON = True
r, s = case(cart_said_no=False)
check("on: page flicker 1.5 min after an alert (cart never said no) stays quiet", not r, r)
check("on: page flicker sets no big marker", not s["fc_1"].get("fc_big_at"), s["fc_1"])
r, s = case(cart_said_no=True)
check("on: cart said no, 500 back 1.5 min later alerts", len(r) == 1, r)
check("on: the comeback clears the cart-gone marker", not s["fc_1"].get("fc_cgone"), s["fc_1"])
r, _ = case(cart_said_no=True, last_min=60 * 18, alerts=(60 * 23, 60 * 20, 60 * 18))
check("on: cart said no, capped car with 623 back alerts", len(r) == 1, r)

B.FC_BIG_ON = False
r, s = case(cart_said_no=False)
check("off: page flicker not shadow-logged", not r and not s["_meta"].get("big_shadow"), s["_meta"])
r, s = case(cart_said_no=True)
check("off: real comeback still shadow-logged", not r and len(s["_meta"].get("big_shadow") or []) == 1, s["_meta"])
check("off by default", B.os.getenv("FC_BIG_ON", "false") == "false")

src = open(spec.origin, encoding="utf-8").read()
check("fc_cgone is kept in seen.json", "fc_cgone" in src.split("def merge_and_save_seen")[1][:3000])
check("fc_cgone is set where the cart says no", 'r["fc_cgone"]' in src)

# Telegram's 4096 limit (15 Dec: a 60-car KND list failed "message is too long" and was lost)
calls = []
B._tg_send = lambda i, m, mk=None: calls.append((i, m, mk)) or True
lines = ["🔥 <b>BACK IN STOCK — grab it now</b>"] + [
    f"  [🏁KD] <b>PREORDER CAR NUMBER {k} WITH A LONG NAME BLISTER PACKAGING [PRE-ORDER]</b> 🎯 📦 400 left  ₹1399\n"
    f"https://www.karzanddolls.com/details/preorder-car-number-{k}-with-a-long-name?pid=abcdefghij" for k in range(60)]
big = "\n".join(lines)
mk = {"inline_keyboard": [[{"text": "x", "callback_data": "m:1"}]]}
B.tg(big, mk)
mine = [c for c in calls if c[0] == 0]
check("long message split under Telegram's limit", len(big) > 4096 and mine and all(len(m) <= 4096 for _, m, _ in mine),
      [len(m) for _, m, _ in mine])
check("nothing lost in the split", "\n".join(m for _, m, _ in mine) == big)
check("buttons only on the last part", mine[-1][2] == mk and all(c[2] is None for c in mine[:-1]))
calls.clear()
B.tg("short one", mk)
check("short message sent as is", calls and calls[0][1] == "short one" and calls[0][2] == mk, calls)

print(f"\n{PASS} passed, {FAIL} failed")
sys.exit(1 if FAIL else 0)
