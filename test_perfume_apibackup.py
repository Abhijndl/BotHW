#!/usr/bin/env python3
"""1 Jan: Shopify's bot check has strict spells, and it can change what it refuses at any time. The shop's public
API (made for programs, no token) answered all along, with the same ids, prices and stock on all three Whiff lists.
PERFUME_API_BACKUP=1 reads it while the usual list is unreadable; off, nothing changes. If the API is refused too,
the old way out (the site's own list, pausing, handing over) still works."""
import http.server, importlib.util, json, os, subprocess, sys, threading, time, urllib.parse

os.environ["FLEXY_API"] = "http://127.0.0.1:9"      # never the real one

SRC = sys.argv[1] if len(sys.argv) > 1 else "/home/claude/bothw/perfume.py"
N = [3]               # products in the shop
SOLD = set()          # handles sold out
MODE = {"list": 200, "api": "ok"}
API_CALLS, LIST_CALLS, SENT = [], [], []
lock = threading.Lock()
fails = 0


def shop(i):
    return {"handle": f"b-{i}", "title": f"Brand B{i} Partial", "price": 999 + i, "was": 1499 if i % 2 else None,
            "text": f"Brand B{i} opens bright. A woody, spicy and warm fragrance for evenings."}


class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, d, code=200):
        b = json.dumps(d).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        if u.path.startswith("/gh"):
            return self._send({"workflow_runs": []})
        if u.path.startswith("/whiff"):
            with lock:
                LIST_CALLS.append(u.path)
            if MODE["list"] != 200:
                return self._send({"errors": "Forbidden"}, MODE["list"])
        q = {k: int(v[0]) for k, v in urllib.parse.parse_qs(u.query).items() if k in ("limit", "page")}
        page, size = q.get("page", 1), q.get("limit", 250)
        ps = [shop(i) for i in range(N[0])][(page - 1) * size:page * size]
        self._send({"products": [{"id": 9000 + int(p["handle"][2:]), "handle": p["handle"], "title": p["title"],
                                  "body_html": f"<p>{p['text']}</p>", "variants": [
                                      {"id": 100 + int(p["handle"][2:]), "title": "20 ML", "price": f"{p['price']}.00",
                                       "compare_at_price": p["was"] and f"{p['was']}.00",
                                       "available": p["handle"] not in SOLD}]} for p in ps]})

    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode()
        if self.path.endswith("/dispatches"):
            self.send_response(204)
            self.end_headers()
            return
        if not self.path.startswith("/whiffshop/api/"):
            if self.path.endswith("/sendMessage"):
                with lock:
                    SENT.append(urllib.parse.parse_qs(raw)["text"][0])
            return self._send({"ok": True, "result": [] if self.path.endswith("getUpdates") else {"message_id": 1}})
        d = json.loads(raw)
        with lock:
            API_CALLS.append((self.path, self.headers.get("User-Agent"), d))
        if MODE["api"] == "refused":
            return self._send({"errors": "Forbidden"}, 403)
        if MODE["api"] == "throttled":
            return self._send({"errors": [{"message": "Throttled", "extensions": {"code": "THROTTLED"}}]})
        if d["variables"]["coll"] != "partial-sale":
            return self._send({"data": {"collection": None}})
        start = int(d["variables"]["after"] or 0)
        ps = [shop(i) for i in range(N[0])][start:start + 250]
        more = start + 250 < N[0]
        self._send({"data": {"collection": {"products": {
            "pageInfo": {"hasNextPage": more, "endCursor": str(start + 250)},
            "nodes": [{"handle": p["handle"], "title": p["title"], "description": p["text"], "variants": {"nodes": [
                {"id": f"gid://shopify/ProductVariant/{100 + int(p['handle'][2:])}", "title": "20 ML",
                 "availableForSale": p["handle"] not in SOLD, "price": {"amount": f"{p['price']}.0"},
                 "compareAtPrice": p["was"] and {"amount": f"{p['was']}.0"}}]}} for p in ps]}}}})


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{srv.server_port}"


def check(name, cond, extra=""):
    global fails
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  [{str(extra)[-900:]}]"))
    fails += 0 if cond else 1


def load(setting=None):
    for k in ("PERFUME_BOT_TOKEN", "TELEGRAM_BOT_TOKEN", "PERFUME_WATCHES", "PERFUME_API_BACKUP"):
        os.environ.pop(k, None)
    os.environ["PERFUME_STATE_BRANCH"] = ""
    if setting:
        os.environ["PERFUME_API_BACKUP"] = setting
    spec = importlib.util.spec_from_file_location("perfume_under_test", SRC)
    pf = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pf)
    pf.LOG = []
    pf.log = pf.LOG.append
    os.environ.pop("PERFUME_API_BACKUP", None)
    return pf


W = {"wid": "whiff-partials", "store": "Whiff Culture", "site": f"{BASE}/whiffsite", "coll": "partial-bottles",
     "label": "partials", "new": "NEW PARTIAL", "every": 0.2, "notes": True, "kind": "next",
     "live": f"{BASE}/whiffshop/collections/partial-sale"}

# 1. off: the API is never asked
pf = load()
w = pf.W(**W)
MODE["list"] = 403
got, why = pf.fetch(w)
check("off: a refused list is refused, the API isn't asked", got is None and why == "HTTP 403" and not API_CALLS, (why, API_CALLS))

# 2. on: same items and the same alerts as the usual list
pf = load("1")
w = pf.W(**W)
SOLD.add("b-1")
MODE["list"] = 200
usual, _ = pf.fetch(w)
check("on: while the list can be read, the API isn't asked", usual and not API_CALLS, API_CALLS)
MODE["list"] = 403
LIST_CALLS.clear()
api, why = pf.fetch(w)
check("on: refused, so it reads the API", api is not None and why == "" and len(API_CALLS) == 1, (why, pf.LOG))
check("the site's own list isn't bothered as well", LIST_CALLS == ["/whiffshop/collections/partial-sale/products.json"], LIST_CALLS)
a, b = pf.rows_of(w, usual or []), pf.rows_of(w, api or [])
same = a.keys() == b.keys() and len(a) == 3
check("same bottles, prices and stock", same and all(
    (pf.available(a[k][1]), pf.low_price(a[k][1]), a[k][1][0]["id"]) == (pf.available(b[k][1]), pf.low_price(b[k][1]), b[k][1][0]["id"])
    for k in a), (a, b))
check("an alert reads exactly the same", same and all(pf.alert_text(w, kind, *a[k]) == pf.alert_text(w, kind, *b[k])
      for k in a for kind in ("new", "back")) and "woody, spicy and warm" in pf.alert_text(w, "back", *b["b-0"]), b)
path, ua, body = API_CALLS[0] if API_CALLS else ("", "", {"query": "", "variables": {"coll": ""}})
check("it says it's a program, not a browser", "Mozilla" not in ua and "restock" in ua, ua)
check("it asks for Indian stock of the right list", "country: IN" in body["query"] and body["variables"]["coll"] == "partial-sale", body)
check("still reading, so nothing counts toward a hand-over", not pf._live_refused, pf._live_refused)
API_CALLS.clear()
LIST_CALLS.clear()
pf.fetch(w)
check("while the list rests it isn't asked again", not LIST_CALLS and len(API_CALLS) == 1, (LIST_CALLS, API_CALLS))
pf._live_rest.clear()
MODE["list"] = 200
API_CALLS.clear()
got, _ = pf.fetch(w)
check("the list answers again: back to it", got and not API_CALLS, API_CALLS)

# 3. long lists, and an API that fails
by_api = getattr(pf, "fetch_api", lambda w: (None, ""))
N[0] = 300
got, why = by_api(w)
check("more than 250 bottles: reads every page", got and len(got) == 300 and len({p["id"] for p in got}) == 300, (why, got and len(got)))
N[0] = 3
MODE["api"] = "throttled"
got, why = by_api(w)
check("throttled: no list rather than an empty one", got is None and why, (got, why))
got, why = by_api({**w, "live": f"{BASE}/whiffshop/collections/gone"})
check("no such list: no list rather than an empty one", got is None and why, (got, why))
MODE.update(list=403, api="refused")
got, why = pf.fetch(w)
check("both refused: refused, and it counts toward a hand-over", got is None and why == "HTTP 403"
      and pf._live_refused.get("whiff-partials") == 1, (why, pf._live_refused))


# 4. whole runs: a partial comes back during a block
def run(setting, api, length=5):
    SENT.clear()
    MODE.update(list=403, api=api)
    SOLD.clear()
    items = {f"b-{i}": {"t": f"Brand B{i} Partial", "a": i != 2, "in": True, "p": 999.0 + i, "s": int(time.time() // 86400)} for i in range(3)}
    items["b-2"]["off"] = int(time.time()) - 9000
    f = "/tmp/pf_api.json"
    json.dump({"v": 2, "repair_1227": 1, "hello": "x", "cover": ["whiff-partials"],
               "w": {"whiff-partials": {"items": items, "n": 3, "learnt": True}}}, open(f, "w"))
    for x in ("/tmp/pf_api.stop", "/tmp/pf_api.done"):
        if os.path.exists(x):
            os.remove(x)
    env = {**os.environ, "PERFUME_WATCHES": json.dumps([W]), "PERFUME_MAX_RUN_S": str(length), "PERFUME_STATE": f,
           "PERFUME_STATE_BRANCH": "", "PERFUME_BOT_TOKEN": "T", "PERFUME_CHAT_ID": "1", "TELEGRAM_BOT_TOKEN": "",
           "TELEGRAM_CHAT_ID": "", "TG_BASE": f"{BASE}/tg", "PERFUME_IP_URL": "", "PERFUME_BACKOFF_FIRST_S": "0.5",
           "PERFUME_BACKOFF_S": "1", "PERFUME_LIVE_REST_S": "1", "PERFUME_SALES_FIRST_S": "1000", "PERFUME_SEND_GAP_S": "0",
           "PERFUME_CHAIN": "1", "GH_API": f"{BASE}/gh", "GITHUB_REPOSITORY": "x/y", "GITHUB_TOKEN": "t", "GITHUB_RUN_ID": "1",
           "PERFUME_STOP": "/tmp/pf_api.stop", "PERFUME_DONE": "/tmp/pf_api.done", "GITHUB_ACTIONS": "",
           "PERFUME_API_BACKUP": setting}
    t = time.time()
    r = subprocess.run([sys.executable, SRC], env=env, capture_output=True, text=True, timeout=60)
    return time.time() - t, r.stdout + r.stderr, [x for x in SENT if "B2" in x]


took, out, b2 = run("1", "ok")
check("on: a partial back during a block is announced, once", len(b2) == 1 and "BACK IN STOCK" in b2[0] and "Brand B2 Partial" in b2[0], (b2, out))
check("on: no hand-over, the run goes its full length", took >= 5 and "handing over" not in out and "read failed" not in out, (took, out))
check("on: the log says which way it reads", "reading Shopify's public API instead" in out, out)
took, out, b2 = run("1", "refused")
check("on: the API refused too: hands over as before", took < 5 and "handing over" in out and not b2, (took, out))
took, out, b2 = run("0", "ok")
check("off: that partial is missed and the run hands over", took < 5 and "handing over" in out and not b2, (took, out))
print("ALL PASS" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
