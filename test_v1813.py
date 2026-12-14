#!/usr/bin/env python3
"""v18.13: a Karz & Dolls that answers nothing is rested for KD_DOWN_BACKOFF_S instead of
holding every pass (13 Dec: KND down in ~10% of runs; each fast read cost 10 s, each full read 32 s,
so those runs checked FirstCry's cart 23 times instead of 33)."""
import importlib.util, os, sys, time

os.environ.update({"TELEGRAM_BOT_TOKEN": "T", "TELEGRAM_CHAT_ID": "111", "GITHUB_ACTIONS": "",
                   "CALLMEBOT_WA_PHONE": "", "CALLMEBOT_TG_USER": "", "TG_BUTTONS": "false"})
spec = importlib.util.spec_from_file_location("B", sys.argv[1] if len(sys.argv) > 1 else "/home/claude/bothw/bot.py")
B = importlib.util.module_from_spec(spec)
spec.loader.exec_module(B)
B.SEEN_FILE = "/tmp/v1813_seen.json"
B.FC_CARTLOG = "/tmp/v1813_cartlog.jsonl"
B.tg = lambda *a, **k: None

PASS = FAIL = 0


def check(name, cond, extra=""):
    global PASS, FAIL
    PASS, FAIL = (PASS + 1, FAIL) if cond else (PASS, FAIL + 1)
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  {extra}"))


def reset():
    if hasattr(B, "KD_DOWN_UNTIL"):
        B.KD_DOWN_UNTIL[0] = 0.0


class Dead:
    calls = 0

    def get(self, *a, **k):
        Dead.calls += 1
        raise TimeoutError("Timeout")


class Up:
    calls = 0

    def get(self, u, *a, **k):
        Up.calls += 1

        class R:
            status_code = 200
            text = "<html>" + "x" * 5000 + "</html>"
        return R()


class Half:
    calls = 0

    def get(self, u, *a, **k):
        Half.calls += 1
        if u == B.KD_FAST_URLS[0]:
            return Up().get(u)
        raise TimeoutError("Timeout")


real_http, real_sleep = B.http, B.time.sleep
B.time.sleep = lambda s: None
n_fast = len(B.KD_FAST_URLS)
try:
    # 1. fast read, store dead: tried once, then rested
    reset()
    B.http = Dead()
    B.scrape_karzanddolls(fast=True)
    first = Dead.calls
    out = B.scrape_karzanddolls(fast=True)
    check(f"dead: first fast read asks the store ({first})", 0 < first <= n_fast, first)
    check(f"dead: next fast read is skipped ({Dead.calls - first} more requests)", Dead.calls == first, Dead.calls)
    check("dead: skipped read returns nothing", out == [], out)

    # 2. full read while rested: no requests, sold-out check stays off
    B.KD_HEALTHY[0] = True
    c = Dead.calls
    out = B.scrape_karzanddolls(fast=False)
    check("rested: full read sends nothing", Dead.calls == c, Dead.calls - c)
    check("rested: full read not marked healthy", B.KD_HEALTHY[0] is False)

    # 3. once the rest is over, the store is asked again and read normally
    B.KD_DOWN_UNTIL[0] = time.time() - 1
    B.http = Up()
    B.scrape_karzanddolls(fast=True)
    check(f"after the rest: asked again ({Up.calls})", Up.calls == n_fast, Up.calls)
    check("after the rest: not rested again", B.KD_DOWN_UNTIL[0] < time.time())

    # 4. one shelf answers: no rest, next read asks every shelf again
    reset()
    B.http = Half()
    B.scrape_karzanddolls(fast=True)
    c = Half.calls
    B.scrape_karzanddolls(fast=True)
    check(f"partly up: not rested ({Half.calls - c} requests on the next read)", Half.calls - c == n_fast, Half.calls - c)

    # 5. a dead full read rests the store too
    reset()
    B.http = Dead()
    B.scrape_karzanddolls(fast=False)
    check("dead full read: store rested", B.KD_DOWN_UNTIL[0] > time.time())

    # 6. KD_DOWN_BACKOFF_S=0 turns the rest off
    reset()
    B.KD_DOWN_BACKOFF_S = 0
    Dead.calls = 0
    B.scrape_karzanddolls(fast=True)
    one = Dead.calls
    B.scrape_karzanddolls(fast=True)
    check(f"backoff 0: every read asks ({Dead.calls})", one > 0 and Dead.calls == 2 * one, Dead.calls)
except Exception as e:
    import traceback; traceback.print_exc()
    check("no crash", False, e)
finally:
    B.http, B.time.sleep = real_http, real_sleep

print(f"{PASS} passed, {FAIL} failed")
sys.exit(1 if FAIL else 0)
