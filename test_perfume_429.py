#!/usr/bin/env python3
"""The perfume watcher's fast lane, against fake stores and a fake Telegram."""
import http.server, json, os, subprocess, sys, threading, time, urllib.parse

os.environ["FLEXY_API"] = "http://127.0.0.1:9"      # never the real one

LOG = []          # (time, path)
STATE = {"fast": [{"id": i, "title": f"Partial {i}", "available": True} for i in range(1, 6)], "sent": []}
lock = threading.Lock()


def prod(p):
    return {"id": p["id"], "title": p["title"], "handle": f"h{p['id']}", "body_html": "",
            "variants": [{"id": p["id"] * 10, "title": "Default", "price": "499.00", "available": p["available"]}]}


class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, obj, code=200):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        path = urllib.parse.urlparse(self.path).path
        with lock:
            LOG.append((time.time(), path))
        if path.endswith("/collections.json"):
            return self._send({"collections": []})
        if path.startswith("/fast/collections/fast-list/products.json") and os.environ.get("FAST429"):
            return self._send({}, 429)
        if path.startswith("/fast/collections/fast-list/products.json"):
            with lock:
                ps = [prod(p) for p in STATE["fast"]]
            return self._send({"products": ps})
        if path.startswith("/slow/collections/slow-list/products.json"):
            time.sleep(2.5)                      # a slow store
            return self._send({"products": [prod({"id": 900 + i, "title": f"Slow {i}", "available": True})
                                             for i in range(3)]})
        return self._send({}, 404)

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = urllib.parse.parse_qs(self.rfile.read(n).decode())
        path = urllib.parse.urlparse(self.path).path
        meth = path.rsplit("/", 1)[1]
        if meth == "sendMessage":
            with lock:
                STATE["sent"].append((time.time(), body.get("text", [""])[0]))
            return self._send({"ok": True, "result": {}})
        if meth == "getChat":
            return self._send({"ok": True, "result": {"id": 1}})
        return self._send({"ok": True, "result": []})


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
port = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{port}"
watches = [
    {"wid": "fast-list", "store": "Fast Store", "site": f"{base}/fast", "coll": "fast-list", "label": "partials",
     "new": "NEW PARTIAL", "every": 1},
    {"wid": "slow-list", "store": "Slow Store", "site": f"{base}/slow", "coll": "slow-list", "label": "sale",
     "new": "NEW IN SALE", "every": 1},
]
env = {**os.environ, "PERFUME_WATCHES": json.dumps(watches), "PERFUME_MAX_RUN_S": "22", "PERFUME_STATE": "/tmp/pf_fast.json",
       "PERFUME_STATE_BRANCH": "", "PERFUME_BOT_TOKEN": "T", "PERFUME_CHAT_ID": "1", "TG_BASE": base,
       "PERFUME_IP_URL": "", "PERFUME_FAST": "fast-list", "PERFUME_BURST_EVERY_S": "0.4", "PERFUME_BURST_FOR_S": "60",
       "PERFUME_GUARD_S": "1", "PERFUME_SALES_FIRST_S": "1000", "PERFUME_CHAIN": "0", "PERFUME_SEND_GAP_S": "0.1",
       "PERFUME_STOP": "/tmp/pf_fast.stop", "PERFUME_DONE": "/tmp/pf_fast.done", "GITHUB_ACTIONS": ""}
for f in ("/tmp/pf_fast.json", "/tmp/pf_fast.stop", "/tmp/pf_fast.done"):
    if os.path.exists(f):
        os.remove(f)
t0 = time.time()
proc = subprocess.Popen([sys.executable, sys.argv[1] if len(sys.argv) > 1 else "/home/claude/bothw/perfume.py"],
                        env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
time.sleep(8)
with lock:
    STATE["fast"].append({"id": 77, "title": "Partial NEW 77", "available": True})
    t_new = time.time()
out, _ = proc.communicate(timeout=60)
print(out[-1500:])

PASS = FAIL = 0


def check(name, cond, extra=""):
    global PASS, FAIL
    PASS += bool(cond)
    FAIL += not cond
    print("PASS" if cond else "FAIL", name, "" if cond else extra)


fast = [t for t, p in LOG if p.startswith("/fast/collections/fast-list")]
slow = [t for t, p in LOG if p.startswith("/slow/collections/slow-list")]
before = [b - a for a, b in zip(fast, fast[1:]) if b < t_new]
after = [b - a for a, b in zip(fast, fast[1:]) if a > t_new + 1]
alert = [t for t, txt in STATE["sent"] if "NEW 77" in txt]
check("the fast list is read about every second, slow reads elsewhere don't hold it up",
      before and max(before) < 1.6, before)
check("the slow list keeps being read too", len(slow) >= 4, len(slow))
check("a new partial is announced within ~1.5 s", alert and alert[0] - t_new < 1.6, (alert, t_new))
check("after news, the fast list is read every BURST_EVERY", after and max(after) < 0.9, after)
check("the run ends on time and says so", "stopped after" in out and time.time() - t0 < 40)
st = json.load(open("/tmp/pf_fast.json"))
check("both lists are in the memory", set(st["w"]) == {"fast-list", "slow-list"} and st["run"]["checks"] > 20,
      (list(st["w"]), st.get("run")))
check("only one alert for the new partial", len(alert) == 1, STATE["sent"])
print(f"\n{PASS} PASS, {FAIL} FAIL")
sys.exit(1 if FAIL else 0)
