#!/usr/bin/env python3
"""Offline checks for the v18 changes (fakes for every website and Telegram)."""
import importlib.util, json, os, sys, time, threading

os.environ.update({"TELEGRAM_BOT_TOKEN": "T", "TELEGRAM_CHAT_ID": "111,-1002", "FC_WWW_RATE": "5",
                   "FC_WWW_PAUSE_S": "10", "HEALTH_WARN_H": "0.0003", "GITHUB_ACTIONS": "",
                   "CALLMEBOT_WA_PHONE": "", "CALLMEBOT_TG_USER": ""})
spec = importlib.util.spec_from_file_location("B", sys.argv[1] if len(sys.argv) > 1 else "/home/claude/bothw/bot.py")
B = importlib.util.module_from_spec(spec)
spec.loader.exec_module(B)

PASS = FAIL = 0


def check(name, cond, extra=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print("PASS", name)
    else:
        FAIL += 1
        print("FAIL", name, extra)


class R:
    def __init__(self, code=200, body=None, text=""):
        self.status_code = code
        self._b = body
        self.text = text or (json.dumps(body) if body is not None else "")
        self.cookies = {}
        self.ok = code == 200
        self.headers = {}

    def json(self):
        return self._b


class FakeHTTP:
    def __init__(self):
        self.calls = []
        self.routes = []
        self.lock = threading.Lock()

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

# ── 1. the www pacer ──────────────────────────────────────────────────────────
F.route("www.firstcry.com/pace", lambda m, u, k: R(200, {}))
p = B._FCPace(5.0)
t0 = time.time()
ths = [threading.Thread(target=lambda: p.request("get", "https://www.firstcry.com/pace")) for _ in range(6)]
[t.start() for t in ths]
[t.join() for t in ths]
times = sorted(c[0] for c in F.calls if "pace" in c[2])
gaps = [b - a for a, b in zip(times, times[1:])]
check("pacer: 6 parallel requests go one at a time, ~0.2 s apart", len(times) == 6 and min(gaps) >= 0.18, gaps)
F.route("www.firstcry.com/block", lambda m, u, k: R(403, {}))
r = p.request("get", "https://www.firstcry.com/block")
check("pacer: a 403 pauses the website and halves the pace", p.paused() and abs(p.rate - 2.5) < 1e-9)
try:
    p.request("get", "https://www.firstcry.com/pace")
    check("pacer: while paused, requests are refused", False)
except B._FCPaused:
    check("pacer: while paused, requests are refused", True)

# ── 2. the never-left rule and the daily caps ────────────────────────────────
def rec(pid, name, stock, **kw):
    d = {"id": pid, "source": kw.pop("source", "firstcry"), "name": name, "url": "u", "price": "₹179",
         "stock": stock}
    d.update(kw)
    return d


now = time.strftime("%Y-%m-%dT%H:%M:%S")
old = "2026-11-01T00:00:00"
seen = {"fc_1": {"stock": "out_of_stock", "name": "Majorette Porsche Racing Die Cast Free Wheel Model Toy Car - Blue",
                 "source": "firstcry", "alerted_new": True, "fc_cart": "y", "last_restock_alert": old},
        "fc_2": {"stock": "out_of_stock", "name": "Hot Wheels Porsche 911 GT3", "source": "firstcry",
                 "alerted_new": True, "fc_cart": "n", "last_restock_alert": old},
        "fc_3": {"stock": "out_of_stock", "name": "Hot Wheels Porsche 918 Spyder", "source": "firstcry",
                 "alerted_new": True, "fc_cart": "y", "fc_gone": old, "last_restock_alert": old},
        "kd_1": {"stock": "out_of_stock", "name": "MINI GT PORSCHE 911 GT3 R", "source": "karzdolls",
                 "alerted_new": True, "last_restock_alert": old},
        "fc_4": {"stock": "out_of_stock", "name": "Hot Wheels Lamborghini Countach", "source": "firstcry",
                 "alerted_new": True, "fc_cart": "n", "last_restock_alert": old,
                 "alert_log": [now, now, now]},
        "fc_5": {"stock": "out_of_stock", "name": "Hot Wheels Datsun 620 Treasure Hunt", "source": "firstcry",
                 "alerted_new": True, "fc_cart": "n", "last_restock_alert": old,
                 "alert_log": [now, now, now, now]},
        "fc_6": {"stock": "out_of_stock", "name": "Hot Wheels Rodger Dodger", "source": "firstcry",
                 "alerted_new": True, "fc_cart": "n", "last_restock_alert": old, "alert_log": [now]}}
cur = {k: rec(k, v["name"], "in_stock", source=v["source"], fc_cart="y" if v["source"] == "firstcry" else None)
       for k, v in seen.items()}
ch = B.compute_changes(cur, seen)
back = {d["id"] for d in ch["restocks"]}
check("never left: cart said yes all along → no alert", "fc_1" not in back)
check("cart said no before → alert", "fc_2" in back)
check("page sold none before (fc_gone) → alert", "fc_3" in back)
check("Karz & Dolls is untouched by the FirstCry rule", "kd_1" in back)
check("🎯 car with 3 alerts in 24 h is kept quiet", "fc_4" not in back)
check("a Treasure Hunt isn't capped", "fc_5" in back)
check("any other car: 1 alert in 24 h", "fc_6" not in back)
check("its gone-mark is cleared once it's back", not seen["fc_3"].get("fc_gone") and cur["fc_3"].get("fc_gone") == "")
check("the alert is logged", len(seen["fc_2"].get("alert_log") or []) == 1)
B.merge_and_save_seen.__globals__["SEEN_FILE"] = "/tmp/v18_seen.json"
B.SEEN_FILE = "/tmp/v18_seen.json"
B.merge_and_save_seen(seen, cur)
saved = json.load(open("/tmp/v18_seen.json"))
check("alert_log survives the save", saved["fc_2"].get("alert_log") and "fc_gone" not in saved["fc_3"])

# ── 3. Shopify stores ─────────────────────────────────────────────────────────
prods = [
    {"id": 101, "title": "Hot Wheels K case Super Treasure Hunt : 94 Toyota Supra", "vendor": "Zoomsters",
     "product_type": "", "tags": [], "handle": "sth-supra",
     "variants": [{"id": 9001, "available": True, "price": "999.00", "compare_at_price": None}]},
    {"id": 102, "title": "(MGT01006) RB VCARB 01 #3", "vendor": "Mini GT", "product_type": "Diecast", "tags": [],
     "handle": "mgt", "variants": [{"id": 9002, "available": False, "price": "1499.00"}]},
    {"id": 103, "title": "Majorette Street Cars – Audi R8 (Pink)", "vendor": "Majorette", "product_type": "",
     "tags": ["Chaser Edition"], "handle": "r8", "variants": [{"id": 9003, "available": True, "price": "499"}]},
    {"id": 104, "title": "Barbie Dreamhouse", "vendor": "Mattel", "product_type": "Dolls", "tags": [],
     "handle": "b", "variants": [{"id": 9004, "available": True, "price": "5000"}]},
    {"id": 105, "title": "Hot Wheels Mainline 2026 Porsche 911 GT3", "vendor": "x", "product_type": "", "tags": [],
     "handle": "rd", "variants": [{"id": 9005, "available": True, "price": "199", "compare_at_price": "249"}]},
    {"id": 106, "title": "Hot Wheels Mainline 2026 Rodger Dodger", "vendor": "x", "product_type": "", "tags": [],
     "handle": "rd2", "variants": [{"id": 9006, "available": True, "price": "199"}]},
]
recs = B._shop_records("zoomsters.in", prods)
ids = [r["id"] for r in recs]
check("shop: your cars, Mini GT and a Majorette chaser kept; the doll and a plain mainline left out",
      ids == ["shop_zoomsters_101", "shop_zoomsters_102", "shop_zoomsters_103", "shop_zoomsters_105"], ids)
r101 = recs[0]
check("shop: straight-to-checkout link", r101.get("buy_url") == "https://zoomsters.in/cart/9001:1")
check("shop: Mini GT vendor named", recs[1]["name"].startswith("Mini GT "))
check("shop: chaser tag from the store's tags", "[CHASE]" in recs[2]["name"], recs[2]["name"])
check("shop: MRP shown when on sale", recs[3]["mrp"] == "₹249" and recs[3]["price"] == "₹199")
check("shop: Majorette chaser isn't excluded", not B._fc_excluded(recs[2]["name"], "shop_zoomsters"))

pages = {1: prods}
F.route("zoomsters.in/products.json", lambda m, u, k: R(200, {"products": pages.get(int(u.split("page=")[1]), [])}))
F.route("torquetribe.in/products.json", lambda m, u, k: R(429, {}))
B.SHOPS_FAST[:] = ["zoomsters.in", "torquetribe.in"]
B.SHOPS_SLOW[:] = []
got = B.scrape_shops({"_meta": {}})
got1 = B.scrape_shops({"_meta": {}})
check("shop scan: one store a time; the one saying 429 is left alone", len(got) == 4 and got1 == []
      and "torquetribe.in" in B._SHOP_OFF)
got2 = B.scrape_shops({"_meta": {}})
check("shop scan: a store just read isn't read again", got2 == [])

ch = {"new_listings": [dict(r, stock="in_stock") for r in recs], "restocks": [], "price_drops": [], "back_soon": []}
notes = B._shop_summary(ch)
kept = [d["id"] for d in ch["new_listings"]]
check("shop summary: 🎯 cars stay for their own alerts", "shop_zoomsters_101" in kept and "shop_zoomsters_103" in kept)
check("shop summary: the rest (a plain Mini GT) become one line",
      len(notes) == 1 and "Zoomsters" in notes[0] and "shop_zoomsters_102" not in kept, notes)

# ── 4. messages, buttons, mute ───────────────────────────────────────────────
many = [rec(f"fc_{i}", f"Hot Wheels Porsche 911 #{i}", "in_stock") for i in range(10, 20)]
msgs = B.build_alert_msgs({"new_listings": many, "restocks": [], "price_drops": [], "back_soon": []})
solo = [m for m in msgs if len(m[1]) == 1]
check("a big drop: at most SOLO_MAX messages of their own, the rest shared",
      len(solo) == B.SOLO_MAX and len(msgs) == B.SOLO_MAX + 1 and len(msgs[-1][1]) == 10 - B.SOLO_MAX,
      [(len(m[1])) for m in msgs])
kb = B.mute_buttons(msgs[0][1])
check("solo message: one 🔕 button", kb["inline_keyboard"][0][0]["callback_data"] == "m:fc_10")

sent = []
F.route("api.telegram.org", lambda m, u, k: (sent.append((u.rsplit("/", 1)[1], k.get("data"))), R(200, {"ok": True, "result": []}))[1])
B.tg("hello", kb)
check("tg sends the buttons to both chats", sum(1 for s in sent if s[0] == "sendMessage" and "reply_markup" in s[1]) == 2)

upd = {"ok": True, "result": [
    {"update_id": 5, "callback_query": {"id": "q1", "from": {"id": 999}, "data": "m:fc_10", "message": {}}},
    {"update_id": 6, "callback_query": {"id": "q2", "from": {"id": 111}, "data": "m:fc_10",
                                        "message": {"chat": {"id": 111}, "message_id": 7,
                                                    "reply_markup": kb}}},
    {"update_id": 7, "message": {"chat": {"id": 111}, "text": "/muted"}}]}
calls = []


def tgfake(m, u, k):
    meth = u.rsplit("/", 1)[1]
    calls.append((meth, k.get("data") or {}))
    if meth == "getUpdates":
        return R(200, upd)
    return R(200, {"ok": True, "result": True})


F.route("api.telegram.org", tgfake)
s2 = {"fc_10": {"name": "Hot Wheels Porsche 911 #10"}, "_meta": {}}
B.tg_updates(s2)
check("a tap by someone else is ignored", "fc_10" in s2["_meta"]["mute"] and
      any(c[0] == "answerCallbackQuery" and "owner" in c[1].get("text", "") for c in calls))
check("your tap mutes the car", "fc_10" in B.muted_ids(s2))
check("the button turns into 🔔 Unmute",
      any(c[0] == "editMessageReplyMarkup" and "u:fc_10" in c[1].get("reply_markup", "") for c in calls))
check("/muted answers with the list", any(c[0] == "sendMessage" and "muted" in c[1].get("text", "") for c in calls))
check("updates are acknowledged", s2["_meta"]["tg_upd"] == 7)

# ── 5. health notes ───────────────────────────────────────────────────────────
calls.clear()
s3 = {"_meta": {}}
B._HEALTH.clear()
B._health_fail("kd", "HTTP 502")
B.health_check(s3)
check("no note right away", not any(c[0] == "sendMessage" for c in calls))
time.sleep(1.3)
B._health_fail("kd", "HTTP 502")
B.health_check(s3)
warned = {c[1].get("text") for c in calls if c[0] == "sendMessage" and "Karz" in c[1].get("text", "")}
check("a store down for longer than HEALTH_WARN_H gets one note", len(warned) == 1, calls)
n_before = len(calls)
B.health_check(s3)
check("…and only one", len(calls) == n_before)
B._health_ok("kd")
B.health_check(s3)
check("…and an all-clear when it's back", any("can be read again" in c[1].get("text", "") for c in calls))

# ── 6. FirstCry: the cart decides between list reads, and while the website pauses us
cart_ans = {}


def cart(m, u, k):
    body = json.loads(k["data"])
    ids = [x.split("^")[1] for x in body["pro"].split("*")]
    items = []
    for p_ in ids:
        n = cart_ans.get(p_, 0)
        items.append({"ProductID": p_, "CurrentStock": n, "IsServicable": n, "warehouseid": "20" if n else "0",
                      "NoOfPinCodeToCheck": 0, "ProductName": "x", "ActualPrice": 179, "MRP": 179,
                      "EstimatedDeliveryDate": "2026-11-25 00:00:00"})
    res = {"LoadCartResult": json.dumps({"pOrderSummary": {"ShipPinCode": "248001", "PurchaseOrderItemList": items}})}
    return R(200, res)


F.route("fcappservices.in", cart)
prev = {"fc_24999461": {"stock": "out_of_stock", "name": "Hot Wheels Porsche 911 GT3 RS", "source": "firstcry",
                        "alerted_new": True, "fc_cart": "n", "url": "u"},
        "fc_24999462": {"stock": "in_stock", "name": "Hot Wheels Nissan Skyline GT-R", "source": "firstcry",
                        "alerted_new": True, "fc_cart": "y", "url": "u"}}
cart_ans.update({"24999461": 3, "24999462": 4})
B.FC_THROTTLED[0] = time.time() + 30          # the website is pausing us
B._FC_PACE.pause_until = time.time() + 30
out = B.scrape_firstcry(prev, full=False)
check("website paused: the cart is still asked (no empty pass)", any("fcappservices" in c[2] for c in F.calls))
check("first yes while pages can't be read: wait for a second one", not any(r["stock"] == "in_stock" and
      r["id"] == "fc_24999461" for r in out), out)
B._FC_CY["24999461"] -= 25                     # 25 s later the cart says yes again
prev2 = dict(prev)
out = B.scrape_firstcry(prev2, full=False)
hit = [r for r in out if r["id"] == "fc_24999461"]
check("second yes ≥ 20 s later: in stock, its page marked unread",
      hit and hit[0]["stock"] == "in_stock" and hit[0].get("fc_page_unchecked"), hit)
line = B._line(dict(hit[0], stock_count=3)) if hit else ""
check("the alert says the page wasn't read", "couldn't be read" in line)
cart_ans["24999462"] = 0
out = B.scrape_firstcry({"fc_24999462": prev["fc_24999462"]}, full=False)
gone = [r for r in out if r["id"] == "fc_24999462"]
check("cart says no: out, and marked gone (its return will be news)",
      gone and gone[0]["stock"] == "out_of_stock" and gone[0].get("fc_gone"), gone)

print(f"\n{PASS} PASS, {FAIL} FAIL")
sys.exit(1 if FAIL else 0)
