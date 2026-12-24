#!/usr/bin/env python3
"""19-24 Dec, 135 alerts: the only three false ones were partials "back" 2, 4 and 8 s after selling out
(Liquid Brun, 9PM Night Out, Khamrah Qahwa); every real return came 29 s or more after. Whiff Culture's
checkout already called Liquid Brun sold out. With PERFUME_BACK_ASK_S set, such a bottle is announced only
once that checkout agrees; no answer, an error or 60 s in the list still sends it, so none is lost."""
import contextlib, http.server, importlib.util, io, json, os, subprocess, sys, threading, time, urllib.parse

SRC = sys.argv[1] if len(sys.argv) > 1 else "/home/claude/bothw/perfume.py"
SID = "0a1b2c3d-1111-4222-8333-444455556666"
SHOP = {"says": "gone", "asked": 0, "list": True, "sent": [], "slow": 0}
CLOCK = [1_000_000.0]
lock = threading.Lock()
fails = 0


def prod(av, vid=555, name="Liquid Brun Partial"):
    slug = name.lower().replace(" ", "-")
    return {"id": slug, "handle": slug, "title": name, "body_html": "",
            "variants": [{"id": vid, "title": "20 ML", "price": "1139.00", "available": av}]}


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
        path = urllib.parse.urlparse(self.path).path
        if path == "/shop/collections/partial-sale/products.json":
            with lock:
                return self._send({"products": [prod(SHOP["list"]), prod(True, 556, "Other Partial")]})
        if path == f"/fx/v1/public/session/{SID}":
            return self._send({"data": {"items": [{"variant_id": 555, "out_of_stock": False}],
                                        "pricing": {"total_payable": 1139}}})
        self._send({}, 404)

    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode()
        path = urllib.parse.urlparse(self.path).path
        if path == "/whiff/api/checkout":
            with lock:
                SHOP["asked"] += 1
                says, slow = SHOP["says"], SHOP["slow"]
            time.sleep(slow)
            if says == "gone":           # as the real one answers, 24 Dec
                return self._send({"error": "The product 'Liquid Brun Partial - 20 ML' is already sold out.",
                                   "outOfStockSlugs": ["liquid-brun-partial"]}, 422)
            if says == "error":
                return self._send({"error": "Unable to create checkout"}, 500)
            if says == "refused":
                return self._send({"error": "Too many requests"}, 429)
            return self._send({"success": True, "sessionId": SID, "provider": "flexype",
                               "checkoutUrl": f"https://checkout.flexype.in/?session={SID}"})
        if path.endswith("/sendMessage"):
            with lock:
                SHOP["sent"].append((time.time(), urllib.parse.parse_qs(raw)["text"][0]))
        self._send({"ok": True, "result": [] if path.endswith("getUpdates") else {"message_id": 7}})


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{srv.server_port}"
os.environ["FLEXY_API"] = f"{BASE}/fx"
for k in ("PERFUME_WATCHES", "PERFUME_FLEXY"):
    os.environ.pop(k, None)


def load(ask=None):
    os.environ.pop("PERFUME_BACK_ASK_S", None)
    if ask is not None:
        os.environ["PERFUME_BACK_ASK_S"] = str(ask)
    spec = importlib.util.spec_from_file_location("perfume_under_test", SRC)
    pf = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pf)
    return pf


def run(pf, reads, says="gone", wait=True, kind="next"):
    """Learn it in stock, then the reads: (seconds, in stock[, what the checkout says from here on])."""
    w = pf.W("whiff-partials", "Whiff Culture", f"{BASE}/whiff", "partial-bottles", "partials", "NEW PARTIAL", 2,
             kind=kind, live=f"{BASE}/shop/collections/partial-sale" if kind == "next" else None)
    CLOCK[0] += 100_000          # time only moves on, as in real life
    st, out, ev, t = {"w": {}}, io.StringIO(), [], CLOCK[0]
    SHOP.update(says=says, asked=0)
    with contextlib.redirect_stdout(out):
        pf.check(st, w, t, got=([prod(True), prod(True, 556, "Other Partial")], ""))
        for dt, av, *now_says in reads:
            if now_says:
                SHOP["says"] = now_says[0]
            got, _ = pf.check(st, w, t + dt, got=([prod(av), prod(True, 556, "Other Partial")], ""))
            ev += [(dt, k) for k, *_ in got]
            for th in threading.enumerate() if wait else ():
                if th.name == "flexy":
                    th.join(10)
    return ev, SHOP["asked"], out.getvalue()


def check(name, cond, extra=""):
    global fails
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  [{str(extra)[:700]}]"))
    fails += 0 if cond else 1


OUT = [(3000, False), (3002, False)]                                    # sold out, seen twice
BRUN = OUT + [(3004 + 2 * i, True) for i in range(8)] + [(3020, False), (3022, False)]      # in the list 16 s more
NIGHT = OUT + [(3006, True), (3008, False), (3010, False)]              # 4 s later, for one read

pf = load()
ev, asked, log = run(pf, NIGHT)
check("off by default: the alert goes out as before, nobody is asked", ev == [(3006, "back")] and not asked, (ev, asked))

pf = load(15)
ev, asked, log = run(pf, NIGHT)
check("9PM Night Out, Khamrah Qahwa (one stray read): no alert", ev == [] and asked == 1, (ev, asked, log))
check("... and the log says so, once", log.count("not sent: back 4 s after selling out") == 1
      and "says sold out there already (" in log, log)
ev, asked, log = run(pf, BRUN)
check("Liquid Brun (16 s in the list): no alert, asked again now and then", ev == [] and 2 <= asked <= 6, (ev, asked, log))
check("... one log line, not one per look", log.count("not sent") == 1, log)
ev, asked, log = run(pf, OUT + [(3004 + 2 * i, i % 2 == 0) for i in range(20)])
check("in and out of the list for 40 s: still no alert", ev == [], (ev, log))

ev, asked, log = run(pf, OUT + [(3006, True), (3008, True), (3010, True)], says="yes")
check("a real return 4 s after selling out: sent at the next read, once", ev == [(3008, "back")] and asked == 1, (ev, log))
ev, asked, log = run(pf, OUT + [(3006, True), (3008, True), (3010, True, "yes"), (3012, True), (3014, True)])
check("the checkout catches up a moment later: sent", len(ev) == 1 and 3010 <= ev[0][0] <= 3014, (ev, log))
ev, asked, log = run(pf, OUT + [(3004 + 2 * i, True) for i in range(40)])
check("in the list for 60 s: sent whatever the checkout says", ev == [(3064, "back")] and "still listed after 60 s" in log,
      (ev, log))
ev, asked, log = run(pf, OUT + [(3006, True), (3008, True)], says="error")
check("the checkout has an error: sent", ev == [(3008, "back")], (ev, log))
SHOP["slow"] = 1.5
ev, asked, log = run(pf, OUT + [(3006, True), (3008, True), (3010, True), (3011, True), (3013, True)], wait=False)
SHOP["slow"] = 0
for th in threading.enumerate():
    if th.name == "flexy":
        th.join(10)
check("no answer in 5 s: sent", ev == [(3011, "back")] and "didn't answer, sending it" in log, (ev, log))

ev, asked, log = run(pf, OUT + [(3031, True)])
check("back 29 s after (JPG Scandal, a real one): sent at once, nobody asked", ev == [(3031, "back")] and not asked, (ev, asked))
ev, asked, log = run(pf, NIGHT + [(3600, True)])
check("held once, really back ten minutes later: sent at once", ev == [(3600, "back")] and asked == 1, (ev, asked))
ev, asked, log = run(pf, NIGHT + [(3040, True)])
check("held once, back 30 s later: not muted by the 2-minute guard", ev == [(3040, "back")], (ev, log))
ev, asked, log = run(pf, NIGHT, kind="shopify")
check("other shops: as before", ev == [(3006, "back")] and not asked, (ev, asked))
ev, asked, log = run(pf, OUT + [(3006, True), (3008, True)], says="refused")
ev2, asked2, _ = run(pf, NIGHT)
check("the shop refuses the bot: sent, and not asked again for a while",
      ev == [(3008, "back")] and ev2 == [(3006, "back")] and asked2 == 0, (ev, ev2, asked2))

# a whole run against stand-in shops: sold out, 3 s later back for 5 s (false), then really back
if SRC.endswith("perfume.py"):
    for f in ("/tmp/pf_ask.json", "/tmp/pf_ask.stop", "/tmp/pf_ask.done"):
        if os.path.exists(f):
            os.remove(f)
    SHOP.update(says="gone", asked=0, list=True, sent=[])
    watch = [{"wid": "whiff-partials", "store": "Whiff Culture", "site": f"{BASE}/whiff", "coll": "partial-bottles",
              "label": "partials", "new": "NEW PARTIAL", "every": 1, "kind": "next",
              "live": f"{BASE}/shop/collections/partial-sale"}]
    env = {**os.environ, "PERFUME_WATCHES": json.dumps(watch), "PERFUME_MAX_RUN_S": "24", "PERFUME_BACK_ASK_S": "15",
           "PERFUME_STATE": "/tmp/pf_ask.json", "PERFUME_STATE_BRANCH": "", "PERFUME_BOT_TOKEN": "T",
           "PERFUME_CHAT_ID": "1", "TELEGRAM_BOT_TOKEN": "", "TELEGRAM_CHAT_ID": "", "TG_BASE": BASE,
           "PERFUME_IP_URL": "", "PERFUME_SALES_FIRST_S": "1000", "PERFUME_CHAIN": "0", "PERFUME_SEND_GAP_S": "0.1",
           "PERFUME_STOP": "/tmp/pf_ask.stop", "PERFUME_DONE": "/tmp/pf_ask.done", "GITHUB_ACTIONS": ""}
    pr = subprocess.Popen([sys.executable, SRC], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    marks = {}
    for dt, now in ((4, dict(list=False)), (5, dict(list=True)), (5, dict(list=False)), (4, dict(list=True, says="yes"))):
        time.sleep(dt)
        with lock:
            SHOP.update(now)
            marks[len(marks)] = time.time()
    out, _ = pr.communicate(timeout=60)
    alerts = [(t, x) for t, x in SHOP["sent"] if "Liquid Brun" in x]
    check("whole run: the false return sent nothing", not [a for a in alerts if a[0] < marks[3]], (alerts, out[-1500:]))
    check("whole run: the real one is announced within 4 s, once",
          len(alerts) == 1 and 0 < alerts[0][0] - marks[3] < 4 and "BACK IN STOCK" in alerts[0][1],
          (marks, alerts, out[-1500:]))
    check("whole run: ends cleanly", pr.returncode == 0 and "stopped after" in out and "Traceback" not in out, out[-800:])

print("ALL PASS" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
