#!/usr/bin/env python3
"""v18.7: the daily self-check."""
import importlib.util, json, os, sys, time, threading

os.environ.update({"TELEGRAM_BOT_TOKEN": "T", "TELEGRAM_CHAT_ID": "111", "FC_WWW_RATE": "5",
                   "FC_WWW_PAUSE_S": "10", "GITHUB_ACTIONS": "", "CALLMEBOT_WA_PHONE": "", "CALLMEBOT_TG_USER": "",
                   "TG_BUTTONS": "false"})
spec = importlib.util.spec_from_file_location("B", sys.argv[1] if len(sys.argv) > 1 else "/home/claude/bothw/bot.py")
B = importlib.util.module_from_spec(spec)
spec.loader.exec_module(B)
B.SEEN_FILE = "/tmp/v187_seen.json"

PASS = FAIL = 0


def check(name, cond, extra=""):
    global PASS, FAIL
    PASS, FAIL = (PASS + 1, FAIL) if cond else (PASS, FAIL + 1)
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  {extra}"))
import calendar

LOG = "/tmp/v187_cartlog.jsonl"
B.FC_CARTLOG = LOG
now = calendar.timegm(time.strptime("2026-12-08T15:30:00", "%Y-%m-%dT%H:%M:%S"))     # 21:00 India time


def ev(t, p, now_, n, tat, page=0, dec="in"):
    return {"t": t, "p": p, "nm": "x", "was": "-", "now": now_, "dec": dec, "f": {"n": n, "tat": tat, "wh": "24"}, "page": page}


FORD, AUDI, BASIC, LINC = "25052763", "25045671", "25099990", "25045679"
evs = [ev("2026-12-08T12:23:04", FORD, "y", 244, "12-15", dec="hold"),       # landed, not on sale
       ev("2026-12-08T12:30:50", FORD, "y", 239, "6-7", dec="hold"),         # on sale from the Profile
       ev("2026-12-08T13:27:16", FORD, "gone", 0, "12-15", dec="out"),       # sold out, no alert in the window
       ev("2026-12-08T09:00:00", AUDI, "y", 5, "6-7", page=5),
       ev("2026-12-08T09:20:00", AUDI, "gone", 0, "6-7", dec="out"),         # alerted at 09:00:30, gone 20 min later
       ev("2026-12-08T10:00:00", BASIC, "y", 30, "5-6", page=30),
       ev("2026-12-08T11:00:00", BASIC, "gone", 0, "5-6", dec="out"),        # not a 🎯 car: not listed
       ev("2026-12-08T03:14:04", LINC, "y", 339, "5-6", dec="hold"),
       ev("2026-12-08T07:30:00", LINC, "gone", 0, "5-6", dec="out")]         # alerted 03:14:12: fine
open(LOG, "w").write("\n".join(json.dumps(e) for e in evs) + "\n")
seen = {"_meta": {"sent": [int(now) - 3600, int(now) - 7200, int(now) - 90000],
                  "health": {"mg": {"since": int(now) - 20000, "warned": int(now) - 9000}}},
        f"fc_{FORD}": {"name": "Hot Wheels Ford GT40 die cast car (Mid Engines series) #21/250 - Black", "source": "firstcry",
                       "auto_watch": True, "alert_log": ["2026-12-08T12:23:11"], "last_restock_alert": "2026-12-08T12:23:11"},
        f"fc_{AUDI}": {"name": "Hot Wheels '94 Audi Avant Rs2 Die Cast Car- Yellow", "source": "firstcry", "auto_watch": True,
                       "alert_log": ["2026-12-08T09:00:30"]},
        f"fc_{BASIC}": {"name": "Hot Wheels Bone Shaker Die cast car - Black", "source": "firstcry"},
        f"fc_{LINC}": {"name": "Hot Wheels '64 Lincoln Continental Die cast model", "source": "firstcry", "auto_watch": True,
                       "alert_log": ["2026-12-08T03:14:12"]}}
txt = B.daily_check(seen, now)
print(txt)
check("counts the alert messages of the last 24 h", "2 alert message(s) sent" in txt, txt)
check("Ford GT40: on sale 18:00-18:57 with no alert in that time", "Ford GT40" in txt and "on sale 18:00–18:57" in txt
      and "239 units" in txt, txt)
check("the Lincoln was alerted: not listed as missed", "Lincoln" not in txt.split("⏱")[0], txt)
check("a non-🎯 car isn't listed", "Bone Shaker" not in txt, txt)
check("Audi gone 20 min after its alert", "Audi Avant" in txt and "&#x27;" not in txt and "alerted 14:30, gone 14:50" in txt, txt)
check("store health", "Can't read: Minifygram" in txt, txt)

seen[f"fc_{FORD}"]["alert_log"].append("2026-12-08T12:31:05")
txt2 = B.daily_check(seen, now)
check("an alert inside the window clears it", "Ford GT40" not in txt2.split("⏱")[0], txt2)

# once a day, at 21:00 India time
sent = []
B.tg = lambda m, *a, **k: sent.append(m)
B._save_seen_file = lambda s: None
real = time.time
time.time = lambda: now - 600                    # 20:50 India time
B.daily_check_due(seen)
check("not before 21:00", not sent, sent)
time.time = lambda: now + 60
B.daily_check_due(seen)
B.daily_check_due(seen)
check("once at 21:00, not again that day", len(sent) == 1 and "Daily check" in sent[0], len(sent))
time.time = real
print(f"\n{PASS} PASS, {FAIL} FAIL")
sys.exit(1 if FAIL else 0)
