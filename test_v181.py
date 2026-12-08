#!/usr/bin/env python3
"""v18.1 checks: a new FirstCry case is never swallowed, and a just-listed car's first yes is news."""
import importlib.util, json, os, sys, time, threading

os.environ.update({"TELEGRAM_BOT_TOKEN": "T", "TELEGRAM_CHAT_ID": "111", "FC_WWW_RATE": "5",
                   "FC_WWW_PAUSE_S": "10", "GITHUB_ACTIONS": "", "CALLMEBOT_WA_PHONE": "", "CALLMEBOT_TG_USER": "",
                   "TG_BUTTONS": "false"})
spec = importlib.util.spec_from_file_location("B", sys.argv[1] if len(sys.argv) > 1 else "/home/claude/bothw/bot.py")
B = importlib.util.module_from_spec(spec)
spec.loader.exec_module(B)
B.SEEN_FILE = "/tmp/v181_seen.json"

PASS = FAIL = 0


def check(name, cond, extra=""):
    global PASS, FAIL
    PASS, FAIL = (PASS + 1, FAIL) if cond else (PASS, FAIL + 1)
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  {extra}"))


class R:
    def __init__(self, code=200, body=None):
        self.status_code, self._b, self.text = code, body, json.dumps(body) if body is not None else ""
        self.cookies, self.ok, self.headers = {}, code == 200, {}

    def json(self):
        return self._b


class FakeHTTP:
    def __init__(self):
        self.calls, self.routes, self.lock = [], [], threading.Lock()

    def route(self, frag, fn):
        self.routes.insert(0, (frag, fn))

    def _do(self, method, url, **kw):
        with self.lock:
            self.calls.append((time.time(), method, url, kw))
        for frag, fn in self.routes:
            if frag in url:
                return fn(method, url, kw)
        return R(404, {})

    def get(self, url, **kw):
        return self._do("get", url, **kw)

    def post(self, url, **kw):
        return self._do("post", url, **kw)


F = FakeHTTP()
B.http = F
SENT = []


def tg(m, u, k):
    if u.endswith("sendMessage"):
        SENT.append((k.get("data") or {}).get("text", ""))
    return R(200, {"ok": True, "result": []})


F.route("api.telegram.org", tg)


def rec(pid, name, stock, **kw):
    d = {"id": f"fc_{pid}", "source": "firstcry", "name": name, "url": f"https://www.firstcry.com/x/{pid}",
         "price": "₹179", "stock": stock, "fc_trusted": True, "stock_ver": B.FC_API_STOCK_VER}
    d.update(kw)
    return d


def base_seen():
    s = {"_meta": {}}
    for pid, nm in ((25052718, "Hot Wheels Ford Bronco"), (25052681, "Hot Wheels Honda Civic Type R"),
                    (24999000, "Hot Wheels Bone Shaker"), (24800000, "Hot Wheels Twin Mill")):
        s[f"fc_{pid}"] = {"stock": "out_of_stock", "name": nm, "source": "firstcry", "alerted_new": True,
                          "fc_cart": "n", "fc_trusted": True, "stock_ver": B.FC_API_STOCK_VER, "url": "u"}
    return s


def keep(seen):
    return [rec(k[3:], v["name"], v["stock"]) for k, v in seen.items() if k.startswith("fc_")]


CASE = [(25045641, "Hot Wheels Toyota AE86 Sprinter Trueno Die Cast Free Wheel Car - Cream", "in_stock"),
        (25045684, "Hot Wheels Ultra Turbofire Die Cast Car - Red", "in_stock"),
        (25045161, "Hot Wheels Nissan Skyline GT-R(BNR34) Die cast car from HW -J-Importss Series #199/250 -Black", "out_of_stock"),
        (25045673, "Hot Wheels Porsche 908-3 Gulf Racing Die Cast Car- Blue Livery", "out_of_stock"),
        (25045680, "Hot Wheels Porsche 911 Turbo Cabriolet Die Cast Car- Silver With Black", "out_of_stock")]
CASE += [(25045600 + i, f"Hot Wheels Basic Car No {i} Die Cast Model - Blue", "out_of_stock") for i in range(17)]

# ── 1. today's case: 22 new cars, ids a little below the newest seen ──────────
seen = base_seen()
SENT.clear()
B._process(seen, keep(seen) + [rec(p, n, s) for p, n, s in CASE], "FirstCry", False)
txt = "\n\n".join(SENT)
check("not swallowed as a burst", "Coverage expanded" not in txt, txt[:300])
check("the in-stock 🎯 AE86 alerts as NEW IN STOCK", "AE86" in txt and "NEW IN STOCK" in txt, txt[:400])
check("the other in-stock car alerts too", "Ultra Turbofire" in txt)
check("the Skyline (listed, not orderable) gets a heads-up", "JUST LISTED" in txt and "Skyline GT-R(BNR34)" in txt, txt)
check("both Porsches in the heads-up", "Porsche 908-3" in txt and "911 Turbo Cabriolet" in txt)
check("heads-up says it can't be ordered to the pincode", f"can't be ordered to {B.FC_PINCODE} yet" in txt)
check("no heads-up spam for the 17 ordinary sold-out cars", "Basic Car No" not in txt, txt)
check("the Skyline waits for its first yes as NEW", seen["fc_25045161"].get("fc_new_pending"))

# ── 2. a real coverage change (old ids) is still absorbed ────────────────────
seen = base_seen()
SENT.clear()
old_ids = [(24100000 + i, f"Hot Wheels Old Model No {i} - Red", "in_stock" if i % 2 else "out_of_stock") for i in range(22)]
B._process(seen, keep(seen) + [rec(p, n, s) for p, n, s in old_ids], "FirstCry", False)
txt = "\n\n".join(SENT)
check("old-id flood: absorbed with one line", "Coverage expanded" in txt and "Old Model" not in txt, txt[:300])

# ── 3. …but a 🎯 car in such a flood still alerts ────────────────────────────
seen = base_seen()
SENT.clear()
mixed = old_ids[:21] + [(24100100, "Hot Wheels Porsche 935 Die Cast Car - White", "in_stock")]
B._process(seen, keep(seen) + [rec(p, n, s) for p, n, s in mixed], "FirstCry", False)
txt = "\n\n".join(SENT)
check("🎯 Porsche alerts even inside a flood", "Porsche 935" in txt and "NEW IN STOCK" in txt, txt[:400])
check("the rest of that flood is absorbed", "Coverage expanded" in txt and "Old Model" not in txt.split("Coverage")[0])

# ── 4. a just-listed car's first cart yes is news; an old car's first answer stays quiet ──
cart_ans = {}


def cart(m, u, k):
    body = json.loads(k["data"])
    items = []
    for p_ in [x.split("^")[1] for x in body["pro"].split("*")]:
        n = cart_ans.get(p_, 0)
        items.append({"ProductID": p_, "CurrentStock": n, "IsServicable": n, "warehouseid": "24" if n else "0",
                      "NoOfPinCodeToCheck": 0, "ProductName": "x", "ActualPrice": 179, "MRP": 179,
                      "EstimatedDeliveryDate": "2026-11-30 00:00:00"})
    return R(200, {"LoadCartResult": json.dumps({"pOrderSummary": {"ShipPinCode": "248001", "PurchaseOrderItemList": items}})})


F.route("fcappservices.in", cart)
now = time.strftime("%Y-%m-%dT%H:%M:%S")
prev = {"fc_25045657": {"stock": "out_of_stock", "name": "Hot Wheels Corvette C7 Z06 (Hw Night Speed Series) - White",
                        "source": "firstcry", "alerted_new": True, "fc_new_pending": now, "fc_trusted": True,
                        "stock_ver": B.FC_API_STOCK_VER, "url": "u"},
        "fc_24000001": {"stock": "out_of_stock", "name": "Hot Wheels Corvette Grand Sport Roadster", "source": "firstcry",
                        "alerted_new": True, "fc_trusted": True, "stock_ver": B.FC_API_STOCK_VER, "url": "u"}}
cart_ans.update({"25045657": 1, "24000001": 2})
B.FC_THROTTLED[0] = time.time() + 60          # product pages can't be read: the cart alone decides
B._FC_PACE.pause_until = time.time() + 60
B.scrape_firstcry(prev, full=False)
for p_ in ("25045657", "24000001"):
    if p_ in B._FC_CY:
        B._FC_CY[p_] -= 25                     # its second yes, 25 s later
out = {r["id"]: r for r in B.scrape_firstcry(prev, full=False)}
new_car, old_car = out.get("fc_25045657") or {}, out.get("fc_24000001") or {}
check("just-listed car: in stock on the cart's word", new_car.get("stock") == "in_stock", new_car)
check("just-listed car: its first yes is not a quiet correction", not new_car.get("fc_first_read"), new_car)
check("older car: first answer still applied quietly", old_car.get("fc_first_read") is True, old_car)
seen4 = json.loads(json.dumps(prev))
ch = B.compute_changes({k: v for k, v in out.items() if k in prev}, seen4)
check("the just-listed car alerts as NEW", [d["id"] for d in ch["new_listings"]] == ["fc_25045657"],
      [(k, [d["id"] for d in v]) for k, v in ch.items()])
check("…and the older car doesn't", not any(d["id"] == "fc_24000001" for k in ch for d in ch[k]))

# ── 5. v18.2: a run queues the next one itself when none is waiting ───────────
os.environ.update({"GITHUB_REPOSITORY": "me/repo", "GITHUB_RUN_ID": "100", "GITHUB_TOKEN": "tok",
                   "GITHUB_WORKFLOW_REF": "me/repo/.github/workflows/monitor.yml@refs/heads/main"})
B._ON_GITHUB, B.RUN_SECONDS, B.CHAIN_LEAD_S = True, 280.0, 90.0
GH = {"runs": [], "dispatch": 204}
gh_calls = []


def gh(m, u, k):
    gh_calls.append((m, u, k))
    if u.endswith("/dispatches"):
        return R(GH["dispatch"], {})
    return R(200, {"workflow_runs": [{"id": 100, "status": "in_progress"}] + GH["runs"]})


F.route("api.github.com", gh)
check("early in the run: nothing asked", B._chain_next(100, False) is False and not gh_calls)
GH["runs"] = [{"id": 101, "status": "pending"}]
gh_calls.clear()
check("a run already waiting: nothing queued", B._chain_next(200, False) is True
      and not any(u.endswith("/dispatches") for _, u, _ in gh_calls))
GH["runs"] = []
gh_calls.clear()
ok = B._chain_next(200, False)
post = [(m, u, k) for m, u, k in gh_calls if u.endswith("/dispatches")]
check("none waiting: the next run is queued", ok is True and len(post) == 1
      and post[0][1] == "https://api.github.com/repos/me/repo/actions/workflows/monitor.yml/dispatches"
      and post[0][2].get("json") == {"ref": "main"} and "tok" in post[0][2]["headers"]["Authorization"], post)
gh_calls.clear()
check("once queued: not asked again", B._chain_next(250, True) is True and not gh_calls)
GH["dispatch"] = 500
check("queueing failed: tried again next pass", B._chain_next(210, False) is False)
B.CHAIN_LEAD_S = 0.0
gh_calls.clear()
check("CHAIN_LEAD_S 0: off", B._chain_next(279, False) is False and not gh_calls)

print(f"\n{PASS} PASS, {FAIL} FAIL")
sys.exit(1 if FAIL else 0)
