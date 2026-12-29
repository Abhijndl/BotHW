#!/usr/bin/env python3
"""25 Dec 20:53 UTC: a run hit its 20 minutes in the middle of a Whiff Culture partials wave (17 alerts in 6 min);
the next run read the page 23 s later and Khadlaj SHIYAAKA SHADOW came in then. PERFUME_BURST_STAY_S lets a run
stay on while the fast lane had news in the last PERFUME_BURST_STAY_NEWS_S. Off (default): only a shadow line."""
import http.server, json, os, subprocess, sys, threading, time, urllib.parse

os.environ["FLEXY_API"] = "http://127.0.0.1:9"      # never the real one

SRC = sys.argv[1] if len(sys.argv) > 1 else "/home/claude/bothw/perfume.py"
T0, SENT = [0.0], []
LENGTH = 5
fails = 0
lock = threading.Lock()


def items():
    t = time.time() - T0[0]
    out = [("a", "A Partial", 1)]
    if t > LENGTH - 1.5:
        out.append(("b", "B Partial", 2))
    if t > LENGTH + 1.5:
        out.append(("c", "C Partial", 3))
    return out


class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, body, code=200, ctype="application/json"):
        b = body.encode() if isinstance(body, str) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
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
        if shop == "whiffsite":
            ps = [{"shopifyId": f"gid://shopify/Product/{n}", "slug": h, "name": t, "brand": "X",
                   "variants": [{"id": f"gid://shopify/ProductVariant/{n}1", "size": "20 ML", "price": 999, "inStock": True}]}
                  for h, t, n in items()]
            return self._send("1:" + json.dumps({"initialProducts": ps}) + "\n", ctype="text/x-component")
        self._send({"products": [{"id": n, "handle": h, "title": t, "body_html": "", "variants": [
            {"id": n * 10 + 1, "title": "20 ML", "price": "999.00", "available": True}]} for h, t, n in items()]})

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode("utf-8", "replace")
        if self.path.endswith("/dispatches"):
            self.send_response(204)
            self.end_headers()
            return
        if self.path.endswith("sendMessage"):
            with lock:
                SENT.append(urllib.parse.unquote_plus(body))
        self._send({"ok": True, "result": [] if self.path.endswith("getUpdates") else {"message_id": 1}})


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{srv.server_port}"


def run(stay):
    SENT.clear()
    watches = [{"wid": "whiff-partials", "store": "Whiff Culture", "site": f"{BASE}/whiffsite", "coll": "partials",
                "label": "partials", "new": "NEW PARTIAL", "every": 0.3, "kind": "next",
                "live": f"{BASE}/whiffshop/collections/partial-sale"}]
    json.dump({"w": {}}, open("/tmp/pf_stay.json", "w"))
    for f in ("/tmp/pf_stay.stop", "/tmp/pf_stay.done"):
        if os.path.exists(f):
            os.remove(f)
    env = {**os.environ, "PERFUME_WATCHES": json.dumps(watches), "PERFUME_MAX_RUN_S": str(LENGTH),
           "PERFUME_STATE": "/tmp/pf_stay.json", "PERFUME_STATE_BRANCH": "", "PERFUME_BOT_TOKEN": "T",
           "PERFUME_CHAT_ID": "1", "TELEGRAM_BOT_TOKEN": "", "TELEGRAM_CHAT_ID": "", "TG_BASE": BASE,
           "PERFUME_IP_URL": "", "PERFUME_SALES_FIRST_S": "1000", "PERFUME_SEND_GAP_S": "0", "PERFUME_GUARD_S": "0",
           "PERFUME_BURST_EVERY_S": "0.3", "PERFUME_BURST_STAY_NEWS_S": "3", "GH_API": f"{BASE}/gh",
           "GITHUB_REPOSITORY": "x/y", "GITHUB_TOKEN": "t", "GITHUB_RUN_ID": "1", "PERFUME_STOP": "/tmp/pf_stay.stop",
           "PERFUME_DONE": "/tmp/pf_stay.done", "GITHUB_ACTIONS": ""}
    for k in ("PERFUME_BURST_STAY_S", "PERFUME_FLEXY", "PERFUME_BACK_ASK_S", "PERFUME_IP_BLOCK_SITES"):
        env.pop(k, None)
    if stay:
        env["PERFUME_BURST_STAY_S"] = stay
    T0[0] = time.time()
    r = subprocess.run([sys.executable, SRC], env=env, capture_output=True, text=True, timeout=60)
    return time.time() - T0[0], r.returncode, r.stdout + r.stderr, "\n".join(SENT)


def check(name, cond, extra=""):
    global fails
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  [{str(extra)[-900:]}]"))
    fails += 0 if cond else 1


took, code, out, sent = run("")
check("off: stops on time", code == 0 and took < LENGTH + 1.2, (took, code, out))
check("off: B alerted, C not (left to the next run)", "B Partial" in sent and "C Partial" not in sent, (sent, out))
check("off: logs that it would have stayed", "shadow: news" in out and "would stay on" in out, out)
took, code, out, sent = run("6")
check("on: stays on and alerts C", code == 0 and "C Partial" in sent and "staying on" in out, (took, sent, out))
check("on: leaves once news goes quiet, within the limit", LENGTH + 3.5 < took < LENGTH + 7, (took, out))
print("ALL PASS" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
