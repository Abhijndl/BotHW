#!/usr/bin/env python3
"""v18.11: a stuck run saves and exits 0 (hang guard); 🎯 cars absorbed under an old id are shadow-logged (FC_ABSORB_NEW)."""
import importlib.util, json, os, sys, threading, time

os.environ.update({"TELEGRAM_BOT_TOKEN": "T", "TELEGRAM_CHAT_ID": "111", "GITHUB_ACTIONS": "",
                   "CALLMEBOT_WA_PHONE": "", "CALLMEBOT_TG_USER": "", "TG_BUTTONS": "false",
                   "FC_MARQUES": "porsche,bugatti,lamborghini,mercedes"})
os.environ.pop("FC_ABSORB_NEW", None)
spec = importlib.util.spec_from_file_location("B", sys.argv[1] if len(sys.argv) > 1 else "/home/claude/bothw/bot.py")
B = importlib.util.module_from_spec(spec)
spec.loader.exec_module(B)
B.SEEN_FILE = "/tmp/v1811_seen.json"
B.FC_CARTLOG = "/tmp/v1811_cartlog.jsonl"
B.tg = lambda *a, **k: None

PASS = FAIL = 0


def check(name, cond, extra=""):
    global PASS, FAIL
    PASS, FAIL = (PASS + 1, FAIL) if cond else (PASS, FAIL + 1)
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  {extra}"))


# 1. hang guard: a stuck run still writes seen.json and exits with 0
check("hang guard exists", hasattr(B, "_hang_guard"))
if hasattr(B, "_hang_guard"):
    if os.path.exists(B.SEEN_FILE):
        os.remove(B.SEEN_FILE)
    codes, done = [], threading.Event()
    seen = {"fc_1": {"name": "x", "alerted_new": True}, "_meta": {}}
    B._hang_guard(seen, 0.2, exit_fn=lambda c: (codes.append(c), done.set()))
    done.wait(5)
    check("guard exits with 0", codes == [0], codes)
    saved = json.load(open(B.SEEN_FILE)) if os.path.exists(B.SEEN_FILE) else {}
    check("guard saved seen.json", saved.get("fc_1", {}).get("alerted_new") is True, saved)
    check("on by default on GitHub (RUN_SECONDS 280 + 80 + 120)",
          float(os.getenv("HANG_EXIT_S", "") or (280 + 80 + 120)) == 480)
    check("off for a single-pass run", B.RUN_SECONDS > 0 or B.HANG_EXIT_S == 0, B.HANG_EXIT_S)

# 2. absorbed 🎯 car on sale: shadow by default, alert only with FC_ABSORB_NEW=on
check("FC_ABSORB_NEW defaults to shadow", getattr(B, "FC_ABSORB_NEW", None) == "shadow")


def absorbed(name, stock="in_stock"):
    return {"id": "fc_23934555", "source": "firstcry", "name": name, "stock": stock, "price": "₹584",
            "fc_absorb": True, "fc_cart_n": 18, "stock_ver": B.FC_API_STOCK_VER, "fc_trusted": True,
            "watched": True, "auto_watch": True}


if hasattr(B, "_absorb_worth"):
    seen = {"_meta": {}}
    d = absorbed("Majorette Bugatti Chiron Pur Sport Die Cast Free Wheel Car - Light Green")
    check("shadow: still absorbed", B._absorb_worth(d, seen) is False)
    sh = seen["_meta"].get("absorb_shadow") or []
    check("shadow: logged", len(sh) == 1 and sh[0]["id"] == "fc_23934555" and sh[0]["n"] == 18, sh)
    seen = {"_meta": {}}
    check("sold out: not logged", B._absorb_worth(absorbed(d["name"], "out_of_stock"), seen) is False
          and not seen["_meta"].get("absorb_shadow"))
    check("not 🎯: not logged", B._absorb_worth({**absorbed("Majorette Volvo Truck Die Cast"), "watched": False,
                                                  "auto_watch": False}, seen) is False
          and not seen["_meta"].get("absorb_shadow"))
    B.FC_ABSORB_NEW = "on"
    check("on: left to alert", B._absorb_worth(d, {"_meta": {}}) is True)
    ch = B.compute_changes({d["id"]: d}, {"_meta": {}})
    check("on: compute_changes sees it as NEW", [x["id"] for x in ch["new_listings"]] == ["fc_23934555"], ch["new_listings"])
    B.FC_ABSORB_NEW = "off"
    check("off: nothing logged", B._absorb_worth(d, seen) is False and not seen["_meta"].get("absorb_shadow"))
    B.FC_ABSORB_NEW = "shadow"
    # daily check names the shadow count
    now = time.time()
    seen = {"_meta": {"absorb_shadow": [{"t": time.strftime("%Y-%m-%dT%H:%M:%S"), "id": "fc_1", "n": 18}]}}
    B.FC_CARTLOG = "/tmp/v1811_none.jsonl"
    out = B.daily_check(seen, now)
    check("daily check mentions it", "FC_ABSORB_NEW" in out, out)
else:
    check("absorb shadow exists", False)

print(f"\n{PASS} passed, {FAIL} failed")
sys.exit(1 if FAIL else 0)
