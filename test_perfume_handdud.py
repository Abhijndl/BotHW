#!/usr/bin/env python3
"""31 Dec 16:06-21:11 UTC Whiff Culture said 403 to every runner: 48 hand-overs, and each fresh runner was
refused on its first read. PERFUME_HANDOFF_DUD=1 stops handing over once the fresh run is refused at once
too; off, it only logs. A hand-over to a runner that isn't refused (a per-address block) is unchanged."""
import http.server, json, os, subprocess, sys, threading, time, urllib.parse

os.environ["FLEXY_API"] = "http://127.0.0.1:9"      # never the real one

SRC = sys.argv[1] if len(sys.argv) > 1 else "/home/claude/bothw/perfume.py"
SEEN = []
lock = threading.Lock()
fails = 0


class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, body, code=200):
        b = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_HEAD(self):
        self.send_response(200)
        self.end_headers()

    def do_GET(self):
        shop = urllib.parse.urlparse(self.path).path.split("/")[1]
        if shop == "gh":
            return self._send({"workflow_runs": []})
        if shop in ("whiffshop", "whiffsite"):
            return self._send({"errors": "Forbidden"}, 403)
        self._send({"products": [{"id": 1, "handle": "a", "title": "A Partial", "body_html": "", "variants": [
            {"id": 11, "title": "20 ML", "price": "999.00", "available": True}]}]})

    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length") or 0))
        if self.path.endswith("/dispatches"):
            with lock:
                SEEN.append("queued")
            self.send_response(204)
            self.end_headers()
            return
        self._send({"ok": True, "result": [] if self.path.endswith("getUpdates") else {"message_id": 1}})


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{srv.server_port}"


def run(setting, handoffs=(), dud=None, length=6):
    SEEN.clear()
    watches = [{"wid": "whiff-partials", "store": "Whiff Culture", "site": f"{BASE}/whiffsite", "coll": "partials",
                "label": "partials", "new": "NEW PARTIAL", "every": 0.2, "kind": "next",
                "live": f"{BASE}/whiffshop/collections/partial-sale"},
               {"wid": "scentoria", "store": "Scentoria", "site": f"{BASE}/scentoria", "coll": "partials",
                "label": "partials", "new": "NEW PARTIAL", "every": 1.5}]
    now = int(time.time())
    st = {"w": {}, "handoffs": [now - x for x in handoffs]}
    if dud is not None:
        st["handoff_dud"] = now - dud
    json.dump(st, open("/tmp/pf_dud.json", "w"))
    for f in ("/tmp/pf_dud.stop", "/tmp/pf_dud.done"):
        if os.path.exists(f):
            os.remove(f)
    env = {**os.environ, "PERFUME_WATCHES": json.dumps(watches), "PERFUME_MAX_RUN_S": str(length),
           "PERFUME_STATE": "/tmp/pf_dud.json", "PERFUME_STATE_BRANCH": "", "PERFUME_BOT_TOKEN": "T",
           "PERFUME_CHAT_ID": "1", "TELEGRAM_BOT_TOKEN": "", "TELEGRAM_CHAT_ID": "", "TG_BASE": BASE,
           "PERFUME_IP_URL": "", "PERFUME_BACKOFF_FIRST_S": "0.5", "PERFUME_BACKOFF_S": "2",
           "PERFUME_LIVE_REST_S": "2", "PERFUME_SALES_FIRST_S": "1000", "PERFUME_SEND_GAP_S": "0",
           "PERFUME_CHAIN": "1", "GH_API": f"{BASE}/gh", "GITHUB_REPOSITORY": "x/y", "GITHUB_TOKEN": "t",
           "GITHUB_RUN_ID": "1", "PERFUME_STOP": "/tmp/pf_dud.stop", "PERFUME_DONE": "/tmp/pf_dud.done",
           "GITHUB_ACTIONS": ""}
    env.pop("PERFUME_HANDOFF_DUD", None)
    env.pop("PERFUME_IP_BLOCK_SITES", None)
    if setting:
        env["PERFUME_HANDOFF_DUD"] = setting
    t = time.time()
    r = subprocess.run([sys.executable, SRC], env=env, capture_output=True, text=True, timeout=60)
    return time.time() - t, r.returncode, r.stdout + r.stderr, json.load(open("/tmp/pf_dud.json"))


def check(name, cond, extra=""):
    global fails
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  [{str(extra)[-900:]}]"))
    fails += 0 if cond else 1


HO = "handing over to a fresh run"
took, code, out, st = run("1", handoffs=(20,))
check("on: the fresh run, refused at once too, stays on", took >= 6 and HO not in out and code == 0
      and "staying on" in out, (took, out))
check("on: it remembers that fresh runners are refused", st.get("handoff_dud"), st)
took, code, out, st = run("1", dud=300)
check("on: a later run in that half hour stays on too", took >= 6 and HO not in out, (took, out))
took, code, out, st = run("1", dud=2000)
check("on: after half an hour it hands over again", took < 5 and HO in out, (took, out))
took, code, out, st = run("1")
check("on: a first hand-over (per-address block) is unchanged", took < 5 and HO in out
      and "staying on" not in out and not st.get("handoff_dud"), (took, out))
took, code, out, st = run("", handoffs=(20,))
check("off: hands over as before, the stay is only logged", took < 5 and HO in out
      and "shadow: a fresh runner was refused at once too" in out, (took, out))
check("off: the next run is queued", SEEN.count("queued") >= 1, SEEN)
print("ALL PASS" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
