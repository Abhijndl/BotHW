#!/usr/bin/env python3
"""v18.10: a big 🎯 batch skips the 24 h cap and the 30 min cooldown (FC_BIG_ON, off = shadow log only)."""
import importlib.util, os, sys, time

os.environ.update({"TELEGRAM_BOT_TOKEN": "T", "TELEGRAM_CHAT_ID": "111", "GITHUB_ACTIONS": "",
                   "CALLMEBOT_WA_PHONE": "", "CALLMEBOT_TG_USER": "", "TG_BUTTONS": "false",
                   "FC_MARQUES": "porsche,corvette,honda"})
spec = importlib.util.spec_from_file_location("B", sys.argv[1] if len(sys.argv) > 1 else "/home/claude/bothw/bot.py")
B = importlib.util.module_from_spec(spec)
spec.loader.exec_module(B)
B.SEEN_FILE = "/tmp/v1810_seen.json"

PASS = FAIL = 0


def check(name, cond, extra=""):
    global PASS, FAIL
    PASS, FAIL = (PASS + 1, FAIL) if cond else (PASS, FAIL + 1)
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  {extra}"))


def ago(m):
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(time.time() - m * 60))


VER = B.FC_API_STOCK_VER


def case(name, n, alerts, last_min, big_at=""):
    pid = "fc_1"
    prev = {"stock": "out_of_stock", "name": name, "source": "firstcry", "alerted_new": True, "auto_watch": True,
            "stock_ver": VER, "fc_trusted": True, "fc_cart": "n", "fc_gone": ago(5), "fc_cgone": ago(5),
            "last_restock_alert": ago(last_min), "alert_log": [ago(m) for m in alerts]}
    if big_at:
        prev["fc_big_at"] = big_at
    d = {"id": pid, "stock": "in_stock", "name": name, "source": "firstcry", "price": "₹179", "auto_watch": True,
         "stock_ver": VER, "fc_trusted": True, "fc_cart": "y", "fc_cart_n": n, "fc_live": "ok", "fc_live_now": True}
    seen = {pid: prev, "_meta": {}}
    ch = B.compute_changes({pid: d}, seen)
    return ch["restocks"], seen


PORSCHE = "Hot Wheels Porsche 911 Turbo Cabriolet Die Cast Car- Silver With Black"
CORV = "Hot Wheels Corvette C7 Z06 (Hw Night Speed Series) Die Cast Model - White"
CRX = "Hot Wheels 1985 Honda Cr-X(Hw J-Imports Series) Die Cast Model -Teal"

B.FC_BIG_ON = True
r, _ = case(PORSCHE, 830, [8], 8)
check("on: 830 units 8 min after a flicker alert alert (cooldown skipped)", len(r) == 1, r)
r, s = case(CORV, 685, [60 * 23, 60 * 20, 60 * 18], 60 * 18)
check("on: 685 units with 3 alerts in 24 h alert (cap skipped)", len(r) == 1, r)
check("on: the skip is remembered", bool(s["fc_1"].get("fc_big_at")), s["fc_1"])
r, _ = case(CRX, 1, [60 * 23, 60 * 20, 60 * 18], 60 * 18)
check("on: a single unit still capped", not r, r)
r, _ = case(CRX, 8, [10], 10)
check("on: under FC_BIG_UNITS still cooled down", not r, r)
r, _ = case(CORV, 685, [60 * 23, 60 * 20, 60 * 18], 60 * 18, big_at=ago(20))
check("on: once per car per FC_BIG_GAP_MIN", not r, r)
r, _ = case(CORV, 685, [], 60 * 30)
check("on: a normal comeback alerts as before", len(r) == 1, r)

B.FC_BIG_ON = False
r, s = case(PORSCHE, 830, [8], 8)
check("off (default): held as before", not r, r)
sh = s["_meta"].get("big_shadow") or []
check("off: shadow-logged", len(sh) == 1 and sh[0]["n"] == 830 and sh[0]["by"] == "cooldown", sh)
r, s = case(CORV, 685, [60 * 23, 60 * 20, 60 * 18], 60 * 18)
check("off: cap shadow-logged", not r and (s["_meta"].get("big_shadow") or [{}])[0].get("by") == "cap", s["_meta"])
check("off by default", os.getenv("FC_BIG_ON") is None and B.os.getenv("FC_BIG_ON", "false") == "false")
check("fc_big_at is kept in seen.json", "fc_big_at" in open(spec.origin).read().split("def merge_and_save_seen")[1][:3000])

B.FC_CARTLOG = "/tmp/v1810_none.jsonl"
txt = B.daily_check(s, time.time())
check("daily check counts the held-back big batches", "1 big 🎯 batch(es) held back" in txt, txt)

print(f"\n{PASS} passed, {FAIL} failed")
sys.exit(1 if FAIL else 0)
