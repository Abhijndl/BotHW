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


# ── v18.3: a batch in the cart while the page says 0 ────────────────────────
cart_ans = {}


def cart(m, u, k):
    body = json.loads(k["data"])
    items = []
    for p_ in [x.split("^")[1] for x in body["pro"].split("*")]:
        n = cart_ans.get(p_, 0)
        items.append({"ProductID": p_, "CurrentStock": n, "IsServicable": n, "warehouseid": "10" if n else "0",
                      "NoOfPinCodeToCheck": 0, "ProductName": "x", "ActualPrice": 164.68, "MRP": 179,
                      "EstimatedDeliveryDate": "2026-12-18 00:00:00"})
    return R(200, {"LoadCartResult": json.dumps({"pOrderSummary": {"ShipPinCode": "248001", "PurchaseOrderItemList": items}})})


F.route("fcappservices.in", cart)
B.FC_THROTTLED[0] = time.time() + 600          # pages aren't read in this test: their last reading stands
B._FC_PACE.pause_until = time.time() + 600


def rec_(pid, name, **kw):
    d = {"stock": "out_of_stock", "name": name, "source": "firstcry", "alerted_new": True, "fc_trusted": True,
         "stock_ver": B.FC_API_STOCK_VER, "url": f"https://www.firstcry.com/hot-wheels/x/{pid}/product-detail",
         "price": "₹179", "fc_cart": "n", "fc_gone": "2026-12-01T12:32:56", "last_restock_alert": "2026-12-01T06:14:13",
         "fc_pgin": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(time.time() - 3 * 3600))}   # (v18.5: its page sold it this morning)
    d.update(kw)
    return d


CARS = {"25052396": ("Hot Wheels '15 Dodge Challenger SRT Die cast car (Speed Blur Series) #24/250 - White", 69, 0),
        "25099001": ("Hot Wheels Bone Shaker Die cast car - Black", 2, 0),
        "25099002": ("Hot Wheels Porsche 911 Turbo Cabriolet Die Cast Car- Silver", 3, 0),
        "25099003": ("Hot Wheels Twin Mill Die cast car - Red", 40, 5)}
prev = {f"fc_{p}": rec_(p, nm) for p, (nm, _, _) in CARS.items()}
prev["fc_25099002"].update(watched=True, auto_watch=True)
for p, (_, n, cs) in CARS.items():
    cart_ans[p] = n
    B._FC_LIVE[p] = {"cs": cs, "at_page": time.time() + 600}

out1 = {r["id"]: r for r in B.scrape_firstcry(prev, full=False)}
d1 = out1.get("fc_25052396") or {}
check("first yes for 69 units with the page at 0: held for a second look", d1.get("stock") == "out_of_stock"
      and d1.get("fc_hold") and d1.get("fc_cart") == "y", {k: d1.get(k) for k in ("stock", "fc_hold", "fc_cart", "fc_live")})
check("page says 5: sells at once (unchanged)", (out1.get("fc_25099003") or {}).get("stock") == "in_stock")

for k, r in out1.items():                      # what the run would save, the first yes 10 s ago
    if k in prev:
        prev[k].update({x: r[x] for x in ("stock", "fc_cart", "fc_hold", "fc_live") if x in r})
        if r.get("fc_hold"):
            prev[k]["fc_hold"] = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(time.time() - 10))
prev["fc_25099003"]["stock"] = "out_of_stock"   # (left out of the second pass's news)
out2 = {r["id"]: r for r in B.scrape_firstcry(prev, full=False)}
d2 = out2.get("fc_25052396") or {}
check("second yes: in stock, marked as landed before its page", d2.get("stock") == "in_stock" and d2.get("fc_fast"),
      {k: d2.get(k) for k in ("stock", "fc_fast", "fc_hold", "stock_count")})
check("🎯 Porsche with 3 units: in stock too", (out2.get("fc_25099002") or {}).get("stock") == "in_stock",
      out2.get("fc_25099002"))
check("ordinary car with 2 units and the page at 0: still held", (out2.get("fc_25099001") or {}).get("stock") != "in_stock",
      out2.get("fc_25099001"))

seen = json.loads(json.dumps(prev))
for k in seen:
    seen[k]["stock"] = "out_of_stock"
ch = B.compute_changes({k: v for k, v in out2.items() if k in seen}, seen)
got = [d["id"] for k in ("new_listings", "restocks") for d in ch.get(k, [])]
check("the Dodge Challenger alerts", "fc_25052396" in got, [(k, [d["id"] for d in v]) for k, v in ch.items()])
txt = "\n".join(B._line(d) for k in ("new_listings", "restocks") for d in ch.get(k, []) if d["id"] == "fc_25052396")
check("alert says how to order while the page says Out of Stock", "tap ♡ to shortlist" in txt and "Shortlist" in txt, txt)
print(txt)

print(f"\n{PASS} PASS, {FAIL} FAIL")
sys.exit(1 if FAIL else 0)
