#!/usr/bin/env python3
"""Whiff Culture, 27 Dec: Shopify says every product is unavailable when asked with an
Accept-Language header, so the bot read the whole store as sold out for ten hours."""
import http.server, importlib.util, json, os, sys, tempfile, threading

os.environ["FLEXY_API"] = "http://127.0.0.1:9"      # never the real one

SRC = sys.argv[1] if len(sys.argv) > 1 else "/home/claude/bothw/perfume.py"
tmp = tempfile.mkdtemp()
os.environ.update(PERFUME_STATE=os.path.join(tmp, "perfume.json"), PERFUME_STATE_BRANCH="")
for k in ("PERFUME_BOT_TOKEN", "TELEGRAM_BOT_TOKEN"):
    os.environ.pop(k, None)
spec = importlib.util.spec_from_file_location("perfume_under_test", SRC)
P = importlib.util.module_from_spec(spec)
spec.loader.exec_module(P)
LOG = []
P.log = lambda m: LOG.append(m)
SEEN = []


class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        lang = self.headers.get("Accept-Language")
        SEEN.append(lang)
        prods = [{"id": i, "title": f"Tester {i}", "handle": f"tester-{i}",
                  "variants": [{"id": 100 + i, "title": "100 ML", "price": "999.00", "available": lang is None}]}
                 for i in range(3)]
        b = json.dumps({"products": prods}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{srv.server_port}"
fails = []


def ok(cond, what):
    print(("PASS " if cond else "FAIL ") + what)
    if not cond:
        fails.append(what)


# 1. the live read sends no Accept-Language, so it sees the real stock
w = {**next(x for x in P.WATCHES if x["id"] == "whiff-testers"), "live": f"{base}/collections/testers", "site": base}
prods, why = P.fetch_live(w)
ok(prods is not None and all(P.available(p["variants"]) for p in prods), f"live read sees stock (got {why or 'rows'})")
ok(SEEN and all(x is None for x in SEEN), f"no Accept-Language sent (sent {SEEN[:1]})")

# 2. other reads keep their header
SEEN.clear()
P.get(f"{base}/x")
ok(SEEN == ["en-IN,en;q=0.9"], "other reads still send en-IN")

# 3. one-off repair of the items the misread marked sold out
t_in, t_out = 1798388263, 1798300000
st = {"w": {"whiff-testers": {"items": {
    "a": {"t": "A", "a": False, "in": True, "off": t_in},
    "b": {"t": "B", "a": False, "in": True, "off": t_out},
    "c": {"t": "C", "a": True, "in": True}}, "n": 3, "learnt": True},
    "scentoria-partials": {"items": {"d": {"t": "D", "a": False, "in": True, "off": t_in}}}}}
with open(os.environ["PERFUME_STATE"], "w") as f:
    json.dump(st, f)
got = P.load()
it = got["w"]["whiff-testers"]["items"]
ok(it["a"]["a"] is True and "off" not in it["a"], "misread item put back in stock")
ok(it["b"]["a"] is False, "item sold out at another time left alone")
ok(got["w"]["scentoria-partials"]["items"]["d"]["a"] is False, "other shops left alone")
got["w"]["whiff-testers"]["items"]["a"].update(a=False, off=t_in)
with open(os.environ["PERFUME_STATE"], "w") as f:
    json.dump(got, f)
ok(P.load()["w"]["whiff-testers"]["items"]["a"]["a"] is False, "repair runs only once")

# 4. putting them back sends nothing: a read that still has them in stock is quiet
st = P.load()
st["w"]["whiff-testers"] = {"items": {f"tester-{i}": {"t": f"Tester {i}", "a": True, "in": True, "al": 1}
                                      for i in range(3)}, "n": 3, "learnt": True}
ev, _ = P.check(st, w, 1798400000, got=(prods, ""))
ok(ev == [], "no back alerts after the repair")

# 5. mass sell-out guard is shadow only: logs, changes nothing
P.MASS_MIN = 3
LOG.clear()
gone = [{**p, "variants": [{**p["variants"][0], "available": False}]} for p in prods]
for t in (1798400100, 1798400200):
    P.check(st, w, t, got=(gone, ""))
ok(any("shadow:" in m and "at once" in m for m in LOG), "shadow line logged")
ok(all(not x["a"] for x in st["w"]["whiff-testers"]["items"].values()), "sold-out handling unchanged")

srv.shutdown()
print("ALL PASS" if not fails else f"{len(fails)} FAILED")
sys.exit(1 if fails else 0)
