#!/usr/bin/env python3
"""v18.12: a dead Karz & Dolls can't stall the run (12 Dec: 252 s full scrape, 3 runs hit the hang guard);
the daily check groups one car's repeat comebacks and says when the daily alert cap kept it quiet."""
import importlib.util, json, os, sys, time

os.environ.update({"TELEGRAM_BOT_TOKEN": "T", "TELEGRAM_CHAT_ID": "111", "GITHUB_ACTIONS": "",
                   "CALLMEBOT_WA_PHONE": "", "CALLMEBOT_TG_USER": "", "TG_BUTTONS": "false"})
spec = importlib.util.spec_from_file_location("B", sys.argv[1] if len(sys.argv) > 1 else "/home/claude/bothw/bot.py")
B = importlib.util.module_from_spec(spec)
spec.loader.exec_module(B)
B.SEEN_FILE = "/tmp/v1812_seen.json"
B.FC_CARTLOG = "/tmp/v1812_cartlog.jsonl"
B.tg = lambda *a, **k: None

PASS = FAIL = 0


def check(name, cond, extra=""):
    global PASS, FAIL
    PASS, FAIL = (PASS + 1, FAIL) if cond else (PASS, FAIL + 1)
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  {extra}"))


# 1. every KND shelf times out: the full scrape gives up after the first wave
_rs = time.sleep


class Dead:
    calls = 0

    def get(self, *a, **k):
        Dead.calls += 1
        _rs(0.3)
        raise TimeoutError("Timeout")


real_http, real_sleep = B.http, B.time.sleep
B.http = Dead()
B.time.sleep = lambda s: real_sleep(min(s, 0.01))
t0 = time.time()
try:
    out = B.scrape_karzanddolls(fast=False)
finally:
    B.http = real_http
    B.time.sleep = real_sleep
took = time.time() - t0
n = len(B.KD_URLS)
check("dead store: nothing read", out == [], out)
check("dead store: not marked healthy", B.KD_HEALTHY[0] is False)
check(f"dead store: stops after the first wave ({Dead.calls} of {2 * n} requests)", Dead.calls <= 10, Dead.calls)
check(f"dead store: quick ({took:.1f}s)", took < 1.5, took)


# 2. one shelf answers: the rest are still read and retried as before
class Half:
    calls = 0

    def get(self, u, *a, **k):
        Half.calls += 1
        if u == B.KD_URLS[0]:
            class R:
                status_code = 200
                text = "<html>" + "x" * 5000 + "</html>"
            return R()
        raise TimeoutError("Timeout")


if hasattr(B, "KD_DOWN_UNTIL"):
    B.KD_DOWN_UNTIL[0] = 0.0          # v18.13: test 1 rested the store
B.http = Half()
B.time.sleep = lambda s: None
try:
    B.scrape_karzanddolls(fast=False)
finally:
    B.http = real_http
    B.time.sleep = real_sleep
check("live store: every shelf still tried", Half.calls >= n, Half.calls)

# 3. daily check: one car flickering all day is one line, and the cap is named
now = time.time()
iso = lambda s: time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(now - s))
evs = []
for k in range(8):
    base = 20 * 3600 - k * 2 * 3600
    evs.append({"t": iso(base), "p": "9", "was": "n", "now": "y", "dec": "in",
                "f": {"n": 5, "tat": "5-6"}, "page": 600})
    evs.append({"t": iso(base - 1800), "p": "9", "was": "y", "now": "gone", "dec": "out", "f": None, "page": None})
with open(B.FC_CARTLOG, "w") as f:
    for e in evs:
        f.write(json.dumps(e) + "\n")
seen = {"fc_9": {"name": "Hot Wheels Porsche 911 GT3 Test", "source": "firstcry", "alerted_new": True,
                 "alert_log": [iso(21 * 3600), iso(20 * 3600 + 30), iso(18 * 3600 - 10)]},
        "_meta": {"sent": [now - 3600]}}
B._is_flagged = lambda d: True
txt = B.daily_check(seen, now)
print(txt)
lines = [l for l in txt.splitlines() if "Porsche 911 GT3 Test" in l]
check("daily check: one line for the car", len(lines) == 1, lines)
check("daily check: says how many times", any("×" in l or "times" in l for l in lines), lines)
check("daily check: names the alert cap", "cap" in txt, txt)

# 4. a comeback the cap kept quiet is recorded, and the daily check reads that record
iso2 = lambda s: time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(time.time() - s))
ts = [iso2(5 * 3600), iso2(3 * 3600), iso2(2 * 3600)]
seen = {"fc_7": {"name": "Hot Wheels Porsche Cap Test", "source": "firstcry", "alerted_new": True,
                 "stock": "out_of_stock", "fc_cart": "n", "fc_gone": ts[2], "fc_trusted": True,
                 "alert_log": list(ts), "last_restock_alert": ts[2]}, "_meta": {}}
cur = {"fc_7": {"id": "fc_7", "name": "Hot Wheels Porsche Cap Test", "source": "firstcry", "stock": "in_stock",
                "fc_cart": "y", "fc_trusted": True, "fc_cart_n": 5, "price": "₹179"}}
ch = B.compute_changes(cur, seen)
check("cap: no alert", not ch.get("restocks"), ch.get("restocks"))
cq = seen["_meta"].get("cap_quiet") or []
check("cap: quiet moment recorded", [q.get("id") for q in cq] == ["fc_7"], cq)
now = time.time()
with open(B.FC_CARTLOG, "w") as f:
    f.write(json.dumps({"t": iso(3000), "p": "7", "was": "n", "now": "y", "dec": "in", "f": {"n": 6, "tat": "4-5"}, "page": 9}) + "\n")
    f.write(json.dumps({"t": iso(600), "p": "7", "was": "y", "now": "n", "dec": "out", "f": {"n": 0}, "page": 0}) + "\n")
seen2 = {"fc_7": {"name": "Hot Wheels Porsche Cap Test", "source": "firstcry", "alerted_new": True},
         "_meta": {"cap_quiet": [{"t": iso(3000), "id": "fc_7"}]}}
txt = B.daily_check(seen2, now)
check("cap: daily check puts it under the cap line, not as a miss",
      "No 🎯 car sold without an alert" in txt and "Cap Test" in txt.split("cap")[-1], txt)

print(f"\n{PASS} passed, {FAIL} failed")
sys.exit(1 if FAIL else 0)
