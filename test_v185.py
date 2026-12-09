#!/usr/bin/env python3
"""v18.5: a page-0 cart batch alerts only once its delivery estimate is normal, and stays in after it does."""
import importlib.util, json, os, sys, time, threading

os.environ.update({"TELEGRAM_BOT_TOKEN": "T", "TELEGRAM_CHAT_ID": "111", "FC_WWW_RATE": "5",
                   "FC_WWW_PAUSE_S": "10", "GITHUB_ACTIONS": "", "CALLMEBOT_WA_PHONE": "", "CALLMEBOT_TG_USER": "",
                   "TG_BUTTONS": "false"})
spec = importlib.util.spec_from_file_location("B", sys.argv[1] if len(sys.argv) > 1 else "/home/claude/bothw/bot.py")
B = importlib.util.module_from_spec(spec)
spec.loader.exec_module(B)
B.SEEN_FILE = "/tmp/v185_seen.json"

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


cart_ans = {}


def cart(m, u, k):
    body = json.loads(k["data"])
    items = []
    for p_ in [x.split("^")[1] for x in body["pro"].split("*")]:
        n, tat = cart_ans.get(p_, (0, "12-15"))
        items.append({"ProductID": p_, "CurrentStock": n, "IsServicable": n, "warehouseid": "24" if n else "0",
                      "NoOfPinCodeToCheck": 0, "ProductName": "x", "ActualPrice": 159.31, "MRP": 179, "TAT": tat,
                      "EDDate": "2026-12-23 00:00:00" if tat == "12-15" else "2026-12-14 00:00:00",
                      "EstimatedDeliveryDate": "2026-12-23 00:00:00" if tat == "12-15" else "2026-12-14 00:00:00"})
    return R(200, {"LoadCartResult": json.dumps({"pOrderSummary": {"ShipPinCode": "248001", "PurchaseOrderItemList": items}})})


F.route("fcappservices.in", cart)
B.FC_THROTTLED[0] = time.time() + 600
B._FC_PACE.pause_until = time.time() + 600
FORD = "25052763"
NAME = "Hot Wheels Ford GT40 die cast car (Mid Engines series) #21/250 - Black"
prev = {f"fc_{FORD}": {"stock": "out_of_stock", "name": NAME, "source": "firstcry", "alerted_new": True,
                       "fc_trusted": True, "stock_ver": B.FC_API_STOCK_VER, "price": "₹179", "fc_cart": "n",
                       "url": f"https://www.firstcry.com/hot-wheels/x/{FORD}/product-detail",
                       "fc_gone": "2026-12-03T06:02:58", "last_restock_alert": "2026-12-01T06:14:13"}}
B._FC_LIVE[FORD] = {"cs": 0, "at_page": time.time() + 600}
check("the Ford GT40 counts as one of your 🎯 cars", B._fc_target(FORD, prev[f"fc_{FORD}"]))


def step(n, tat, hold_back=None):
    cart_ans[FORD] = (n, tat)
    out = {r["id"]: r for r in B.scrape_firstcry(prev, full=False)}
    d = out.get(f"fc_{FORD}") or {}
    v = prev[f"fc_{FORD}"]
    v.update({x: d[x] for x in ("stock", "fc_cart", "fc_hold", "fc_live", "fc_pb", "fc_fast", "fc_landed", "fc_pgin") if x in d})
    if hold_back and d.get("fc_hold"):
        v["fc_hold"] = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(time.time() - hold_back))
    return d


# 17:53: 244 units, 12-15 day delivery, page says Notify me (its page hasn't sold it in days)
def changes_for(d):
    seen_ = json.loads(json.dumps(prev))
    for k in ("stock", "fc_landed"):
        seen_[f"fc_{FORD}"][k] = before_[k]
    return B.compute_changes({f"fc_{FORD}": d}, seen_)


before_ = {"stock": "out_of_stock", "fc_landed": ""}
d = step(244, "12-15", hold_back=10)
check("just landed (12-15 days): not in stock", d.get("stock") != "in_stock", {k: d.get(k) for k in ("stock", "fc_hold", "fc_live")})
ch = changes_for(d)
check("…a 🚚 heads-up instead", [x["id"] for x in ch.get("landed", [])] == [f"fc_{FORD}"]
      and not ch["restocks"] and not ch["new_listings"], {k: [x["id"] for x in v] for k, v in ch.items()})
msgs = B.build_alert_msgs(ch)
txt = "\n".join(m for m, _ in msgs)
check("heads-up says it's not on sale yet, with the units", "LANDED AT FIRSTCRY" in txt and "244 units" in txt
      and "BACK IN STOCK" not in txt, txt)
print(txt)
before_ = {"stock": "out_of_stock", "fc_landed": d.get("fc_landed") or prev[f"fc_{FORD}"].get("fc_landed", "")}
# 18:00: normal delivery - it really is on sale from the Profile (235 sold by 18:57)
d = step(239, "6-7", hold_back=10)
check("normal delivery: held for a second look", d.get("fc_hold") and (d.get("stock") or "out_of_stock") != "in_stock",
      {k: d.get(k) for k in ("stock", "fc_hold", "fc_live")})
d = step(238, "6-7")
check("second look: in stock, orderable from the Profile", d.get("stock") == "in_stock" and d.get("fc_fast"),
      {k: d.get(k) for k in ("stock", "fc_fast", "fc_pb")})
ch = changes_for(d)
check("…and that's the BACK IN STOCK alert", [x["id"] for x in ch["restocks"] + ch["new_listings"]] == [f"fc_{FORD}"], ch)
txt = B._line(d)
check("alert says how to order it from the Profile", "may still say Out of Stock" in txt, txt)
prev[f"fc_{FORD}"]["stock"] = "in_stock"
prev[f"fc_{FORD}"]["fc_pb"] = "cart"
d = step(200, "6-7")
check("selling down, page still 0: stays in (no flip)", (d.get("stock") or prev[f"fc_{FORD}"]["stock"]) == "in_stock",
      {k: d.get(k) for k in ("stock", "fc_pb")})
d = step(0, "12-15")
check("sold out: out", d.get("stock") != "in_stock", {k: d.get(k) for k in ("stock",)})
prev[f"fc_{FORD}"]["stock"] = "out_of_stock"

# the Dodge case: the page sold it this morning, now 0 with 4 units left in the cart
DODGE = "25052396"
prev[f"fc_{DODGE}"] = {"stock": "out_of_stock", "name": "Hot Wheels '15 Dodge Challenger SRT Die cast car - White",
                       "source": "firstcry", "alerted_new": True, "fc_trusted": True, "stock_ver": B.FC_API_STOCK_VER,
                       "price": "₹179", "fc_cart": "n", "url": f"https://www.firstcry.com/hot-wheels/x/{DODGE}/product-detail",
                       "fc_gone": "2026-12-03T07:50:16", "watched": True, "auto_watch": True,
                       "fc_pgin": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(time.time() - 3.3 * 3600))}
B._FC_LIVE[DODGE] = {"cs": 0, "at_page": time.time() + 600}
FORD_SAVE, FORD = FORD, DODGE
d = step(4, "6-7", hold_back=10)
check("Dodge leftover (page sold it 3 h ago): held for a second look", d.get("fc_hold") and d.get("stock") != "in_stock",
      {k: d.get(k) for k in ("stock", "fc_hold", "fc_live")})
d = step(4, "6-7")
check("…then in stock, orderable from the Shortlist", d.get("stock") == "in_stock" and d.get("fc_fast"),
      {k: d.get(k) for k in ("stock", "fc_fast", "fc_pb")})
prev[f"fc_{DODGE}"]["stock"] = "in_stock"
prev[f"fc_{DODGE}"]["fc_pb"] = "cart"
d = step(3, "6-7")
check("…and it stays in while the cart has it (no flip)", (d.get("stock") or prev[f"fc_{DODGE}"]["stock"]) == "in_stock",
      {k: d.get(k) for k in ("stock", "fc_pb")})
d = step(0, "12-15")
check("cart empty: out", d.get("stock") != "in_stock", {k: d.get(k) for k in ("stock",)})

print(f"\n{PASS} PASS, {FAIL} FAIL")
sys.exit(1 if FAIL else 0)
