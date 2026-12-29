#!/usr/bin/env python3
"""The perfume bot's Telegram routing: a hiccup must not switch bots or send the 'tap Start' note."""
import importlib.util, os, sys, time

os.environ["FLEXY_API"] = "http://127.0.0.1:9"      # never the real one

os.environ.update({"PERFUME_BOT_TOKEN": "111:perfume", "PERFUME_CHAT_ID": "",
                   "TELEGRAM_BOT_TOKEN": "222:hw", "TELEGRAM_CHAT_ID": "5550001"})
SRC = sys.argv[1] if len(sys.argv) > 1 else "/home/claude/bothw/perfume.py"
spec = importlib.util.spec_from_file_location("perfume_under_test", SRC)
pf = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pf)
pf.time.sleep = lambda s: None
pf.log = lambda m: LOGS.append(m)

LOGS, SENT, CALLS = [], [], []
MODE = {"getChat": [], "sendMessage": [], "getUpdates": []}


def fake_tg(token, method, params):
    CALLS.append((token, method))
    q = MODE.get(method) or []
    r = q.pop(0) if q else {"ok": True, "result": [] if method == "getUpdates" else {}}
    if method == "sendMessage" and r.get("ok"):
        SENT.append((token, params["chat_id"], params["text"]))
    return r


pf.tg = fake_tg
NET = {"ok": False, "error_code": 0, "description": "TimeoutError"}
GONE = {"ok": False, "error_code": 400, "description": "Bad Request: chat not found"}
BLOCK = {"ok": False, "error_code": 403, "description": "Forbidden: bot was blocked by the user"}
fails = 0


def reset(mode):
    LOGS.clear(); SENT.clear(); CALLS.clear(); pf._dest.clear()
    if hasattr(pf, "_dest_at"):
        pf._dest_at[0] = 0.0
    for k in MODE:
        MODE[k] = list(mode.get(k, []))


def check(name, cond, extra=""):
    global fails
    print(("PASS " if cond else "FAIL ") + name + (f"  [{extra}]" if extra and not cond else ""))
    fails += 0 if cond else 1


connected = {"hello": pf.tag(), "cover": [w["id"] for w in pf.WATCHES]}

# 1. one timeout, then fine: stays on the perfume bot, no note
reset({"getChat": [NET]})
st = dict(connected)
d = pf.ensure_dest(st)
pf.greet(st)
check("one hiccup: retried and kept the perfume bot", d[0] == pf.TOKEN and d[2], d)
check("one hiccup: no 'tap Start' note", not any("tap Start" in t for _, _, t in SENT), SENT)

# 2. Telegram down for the whole check, bot connected before: keep the perfume bot, no note
reset({"getChat": [NET] * 9, "getUpdates": [NET]})
st = dict(connected)
d = pf.ensure_dest(st)
pf.greet(st)
check("outage: still sends with the perfume bot", d[0] == pf.TOKEN and d[2], d)
check("outage: no 'tap Start' note", not SENT, SENT)
check("outage: logs why", any("couldn't check" in m for m in LOGS), LOGS)

# 3. outage and never connected: Hot Wheels bot, but still no note
reset({"getChat": [NET] * 9, "getUpdates": [NET]})
st = {"hello": "hw", "cover": connected["cover"]}
d = pf.ensure_dest(st)
pf.greet(st)
check("outage, never connected: uses the Hot Wheels bot", d[0] == pf.HW_TOKEN, d)
check("outage, never connected: no 'tap Start' note", not any("tap Start" in t for _, _, t in SENT), SENT)

# 4. the chat really is gone: the note is right
reset({"getChat": [GONE]})
st = {"hello": "hw", "cover": connected["cover"]}
d = pf.ensure_dest(st)
pf.greet(st)
check("chat not found: Hot Wheels bot", d[0] == pf.HW_TOKEN, d)
check("chat not found: sends the 'tap Start' note", any("tap Start" in t for _, _, t in SENT), SENT)

# 5. a send blip falls back for that message only
reset({"sendMessage": [NET, NET, NET]})
st = dict(connected)
pf.ensure_dest(st)
ok = pf.send(st, "alert one")
ok2 = pf.send(st, "alert two")
check("send blip: first alert delivered by the Hot Wheels bot", ok and SENT[0][0] == pf.HW_TOKEN, SENT)
check("send blip: next alert back on the perfume bot", ok2 and SENT[-1][0] == pf.TOKEN, SENT)

# 6. blocked: switch for the rest of the run
reset({"sendMessage": [BLOCK]})
st = dict(connected)
pf.ensure_dest(st)
pf.send(st, "alert one")
pf.send(st, "alert two")
check("blocked: both alerts via the Hot Wheels bot", [t[0] for t in SENT] == [pf.HW_TOKEN] * 2, SENT)

# 7. after a hiccup fallback, looks again 5 minutes later
reset({"getChat": [NET] * 9, "getUpdates": [NET]})
st = {"hello": "hw"}
d1 = pf.ensure_dest(st)
MODE["getChat"], MODE["getUpdates"] = [], []   # Telegram is back
if hasattr(pf, "_dest_at"):
    pf._dest_at[0] -= 301
d2 = pf.ensure_dest(st)
check("rechecks after 5 minutes and moves back", d1[0] == pf.HW_TOKEN and d2[0] == pf.TOKEN, (d1, d2))

print("ALL PASS" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
