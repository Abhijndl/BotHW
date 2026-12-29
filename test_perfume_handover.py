#!/usr/bin/env python3
"""Whole runs on a blocked runner address (10 of 381 runs, 19-24 Dec, almost all 3.41.210.x): every Shopify shop
says 429 from the first request. With PERFUME_IP_BLOCK_SITES=3 the run hands over after the second refusals
instead of about 45 s later. One shop refusing, or three hand-overs already, changes nothing. Times are 1/10."""
import http.server, json, os, subprocess, sys, threading, time, urllib.parse

os.environ["FLEXY_API"] = "http://127.0.0.1:9"      # never the real one

SRC = sys.argv[1] if len(sys.argv) > 1 else "/home/claude/bothw/perfume.py"
REFUSE, SEEN = set(), []
lock = threading.Lock()
fails = 0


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
        path = urllib.parse.urlparse(self.path).path
        shop = path.split("/")[1]
        if shop == "gh":
            return self._send({"workflow_runs": []})
        if shop == "whiffsite":              # its cached page always loads
            return self._send('1:{"initialProducts":[{"shopifyId":"gid://shopify/Product/1","slug":"a","name":"A Partial",'
                              '"brand":"X","variants":[{"id":"gid://shopify/ProductVariant/11","size":"20 ML",'
                              '"price":999,"inStock":true}]}]}\n', ctype="text/x-component")
        if shop in REFUSE:
            return self._send({"errors": "Too many requests"}, 429)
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
SHOPS = ("scentoria", "scentira", "sillage", "fheaven")


def run(setting, refuse, handoffs=(), length=9):
    REFUSE.clear()
    REFUSE.update(refuse)
    SEEN.clear()
    watches = [{"wid": "whiff-partials", "store": "Whiff Culture", "site": f"{BASE}/whiffsite", "coll": "partials",
                "label": "partials", "new": "NEW PARTIAL", "every": 0.2, "kind": "next",
                "live": f"{BASE}/whiffshop/collections/partial-sale"}]
    watches += [{"wid": s, "store": s.title(), "site": f"{BASE}/{s}", "coll": "partials", "label": "partials",
                 "new": "NEW PARTIAL", "every": 1.5} for s in SHOPS]
    json.dump({"w": {}, "handoffs": [int(time.time()) - x for x in handoffs]}, open("/tmp/pf_ho.json", "w"))
    for f in ("/tmp/pf_ho.stop", "/tmp/pf_ho.done"):
        if os.path.exists(f):
            os.remove(f)
    env = {**os.environ, "PERFUME_WATCHES": json.dumps(watches), "PERFUME_MAX_RUN_S": str(length),
           "PERFUME_STATE": "/tmp/pf_ho.json", "PERFUME_STATE_BRANCH": "", "PERFUME_BOT_TOKEN": "T", "PERFUME_CHAT_ID": "1",
           "TELEGRAM_BOT_TOKEN": "", "TELEGRAM_CHAT_ID": "", "TG_BASE": BASE, "PERFUME_IP_URL": "",
           "PERFUME_BACKOFF_FIRST_S": "1.5", "PERFUME_BACKOFF_S": "6", "PERFUME_LIVE_REST_S": "6",
           "PERFUME_SALES_FIRST_S": "1000", "PERFUME_SEND_GAP_S": "0", "PERFUME_CHAIN": "1", "GH_API": f"{BASE}/gh",
           "GITHUB_REPOSITORY": "x/y", "GITHUB_TOKEN": "t", "GITHUB_RUN_ID": "1", "PERFUME_STOP": "/tmp/pf_ho.stop",
           "PERFUME_DONE": "/tmp/pf_ho.done", "GITHUB_ACTIONS": ""}
    env.pop("PERFUME_IP_BLOCK_SITES", None)
    if setting:
        env["PERFUME_IP_BLOCK_SITES"] = setting
    t = time.time()
    r = subprocess.run([sys.executable, SRC], env=env, capture_output=True, text=True, timeout=60)
    return time.time() - t, r.returncode, r.stdout + r.stderr


def check(name, cond, extra=""):
    global fails
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  [{str(extra)[-900:]}]"))
    fails += 0 if cond else 1


ALL = SHOPS + ("whiffshop",)
slow, code, out = run("", ALL)
check("off: hands over late, the early signal is only logged", 5.5 < slow < 9 and code == 0 and "shadow: 3 stores" in out
      and "handing over" in out, (slow, code, out))
fast, code, out = run("3", ALL)
check("on: hands over after the second refusals, cleanly", fast < 3.5 and code == 0 and "stopped after" in out
      and "3 stores are refusing this runner (too many requests); handing over to a fresh run" in out, (fast, code, out))
check("on: the next run is queued first", SEEN.count("queued") >= 1, SEEN)
check("on: that's about 4 s sooner here, 40 s in real time", slow - fast > 3, (slow, fast))
took, code, out = run("3", ("scentoria",), length=6)
check("on: one shop refusing is no reason to leave", took >= 6 and "handing over" not in out and code == 0, (took, out))
took, code, out = run("3", ALL, handoffs=(60, 300, 900), length=6)
check("on: three hand-overs in half an hour, then it stays", took >= 6 and "handing over" not in out, (took, out))
print("ALL PASS" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
