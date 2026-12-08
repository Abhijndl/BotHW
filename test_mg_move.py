#!/usr/bin/env python3
"""v18.4: Minifygram moved its database - the reader follows it and says plainly when the shop itself is down."""
import importlib.util, json, os, sys

os.environ.update({"TELEGRAM_BOT_TOKEN": "T", "TELEGRAM_CHAT_ID": "111", "GITHUB_ACTIONS": "",
                   "CALLMEBOT_WA_PHONE": "", "CALLMEBOT_TG_USER": "", "TG_BUTTONS": "false", "MINIFYGRAM_ANON_KEY": ""})
spec = importlib.util.spec_from_file_location("B", sys.argv[1] if len(sys.argv) > 1 else "/home/claude/bothw/bot.py")
B = importlib.util.module_from_spec(spec)
spec.loader.exec_module(B)
PASS = FAIL = 0


def check(name, cond, extra=""):
    global PASS, FAIL
    PASS, FAIL = (PASS + 1, FAIL) if cond else (PASS, FAIL + 1)
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  {extra}"))


class R:
    def __init__(self, code=200, body=None, text=None):
        self.status_code = code
        self._b = body
        self.text = text if text is not None else json.dumps(body)

    def json(self):
        return self._b


ROW = {"id": "c54400b4-7b93-434f-8d78-b5cf97f72208", "slug": "hot-wheels-skyline", "name": "Hot Wheels Nissan Skyline",
       "brand": "Hot Wheels", "category": "Diecast", "price_inr": 499, "mrp_inr": 599, "product_type": "in-stock",
       "badge": "", "is_active": True, "updated_at": "2026-12-05T06:00:00Z", "product_skus": [{"available": 3}]}
NEW, OLD = B._MG_NEW_API, B._MG_OLD_API
calls = []


class FakeHTTP:
    def __init__(self, plan):
        self.plan = plan          # host -> callable(url, headers) -> R or raises

    def get(self, url, headers=None, timeout=None, **kw):
        calls.append((url, dict(headers or {})))
        for host, fn in self.plan.items():
            if url.startswith(host):
                return fn(url, headers or {})
        raise RuntimeError("no route " + url)


def dns(u, h):
    raise Exception("curl: (6) Could not resolve host: seoqlgtbygddyehugjwv.supabase.co (Domain name not found)")


def cf1016(u, h):
    return R(530, text="error code: 1016")


def ok(u, h):
    return R(200, [ROW])


def reset(plan, api=None):
    calls.clear()
    B.http = FakeHTTP(plan)
    B._MG_API[:] = list(api or (NEW, B._MG_NEW_KEY))
    B._MG_FIND_AT[0] = 0.0


# 1. the new address works: products come back, nothing changes
reset({NEW: ok, OLD: dns, "https://minifygram.com": lambda u, h: R(200, text="")})
out = B.scrape_minifygram()
check("new address: reads the products", len(out) == 1 and out[0]["stock"] == "in_stock", out)
check("new address: new-style key sent as apikey only",
      calls and calls[0][1].get("apikey", "").startswith("sb_publishable_") and "Authorization" not in calls[0][1], calls[:1])

# 2. today: both addresses down -> nothing, and a plain reason
reset({NEW: cf1016, OLD: dns, "https://minifygram.com": lambda u, h: R(200, text="<html></html>")})
out = B.scrape_minifygram()
check("shop down: no products, no crash", out == [], out)
check("shop down: says their database is offline", "database is offline" in (B._MG_WHY[0] or ""), B._MG_WHY)

# 3. only the old address answers -> it switches to it
reset({NEW: cf1016, OLD: ok, "https://minifygram.com": lambda u, h: R(200, text="")})
out = B.scrape_minifygram()
check("old address back: reads from it", len(out) == 1 and B._MG_API[0] == OLD, B._MG_API)
check("old address: old JWT key sent as bearer too", any(c[0].startswith(OLD) and "Authorization" in c[1] for c in calls))

# 4. both fail, the site code points at a third address -> found and used
NEXT, NKEY = "https://c--1234-prod.lovable.cloud", "sb_publishable_ZZZZZZZZZZZZZZZZZZZZZZ"
bundle = 'function x(){return sD("%s","%s",{auth:{}})}' % (NEXT, NKEY)
reset({NEW: cf1016, OLD: dns, NEXT: ok,
       "https://minifygram.com/assets/": lambda u, h: R(200, text=bundle),
       "https://minifygram.com": lambda u, h: R(200, text='<script type="module" src="/assets/index-AbC.js"></script>')})
out = B.scrape_minifygram()
check("moved again: finds the address in the site code", len(out) == 1 and B._MG_API == [NEXT, NKEY], B._MG_API)

# 5. the site code isn't searched again within 10 minutes
reset({NEW: cf1016, OLD: dns, "https://minifygram.com": lambda u, h: R(200, text="")})
B.scrape_minifygram()
n1 = sum(1 for c in calls if c[0].startswith("https://minifygram.com"))
calls.clear()
B.scrape_minifygram()
n2 = sum(1 for c in calls if c[0].startswith("https://minifygram.com"))
check("site code searched at most every 10 minutes", n1 >= 1 and n2 == 0, (n1, n2))

# 6. a new-style key refused without a bearer gets one retry with it
reset({NEW: lambda u, h: R(200, [ROW]) if "Authorization" in h else R(401, {"message": "no"}), OLD: dns,
       "https://minifygram.com": lambda u, h: R(200, text="")})
out = B.scrape_minifygram()
check("401 with new key: retried with bearer", len(out) == 1, calls)

# 7. the watermark check uses the address in use
reset({NEXT: lambda u, h: R(200, [{"updated_at": "2026-12-05T07:00:00Z"}])}, api=(NEXT, NKEY))
check("watermark follows the move", B.mg_watermark() == "2026-12-05T07:00:00Z", calls)

# 8. a normal outage (timeout) isn't blamed on the shop's database
check("plain timeout: no database claim", B._mg_down(None, Exception("Read timed out")) is None)
print(f"\n{PASS} PASS, {FAIL} FAIL")
sys.exit(1 if FAIL else 0)
