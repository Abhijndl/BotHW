#!/usr/bin/env python3
"""Whiff Culture: stock comes from its live Shopify store, not its cached pages (the KAAF repeats)."""
import hashlib, http.server, json, os, subprocess, sys, threading, time, urllib.parse

os.environ["FLEXY_API"] = "http://127.0.0.1:9"      # never the real one

SRC = sys.argv[1] if len(sys.argv) > 1 else "/home/claude/bothw/perfume.py"
NO_LIVE = len(sys.argv) > 2 and sys.argv[2] == "nolive"
SENT, LOG = [], []
lock = threading.Lock()
MODE = {"live": "ok"}


def page_prod(brand, name, avail, price=1139):
    slug = f"{brand}-{name}".lower().replace(" ", "-")
    return {"id": slug, "slug": slug, "name": name, "brand": brand, "description": "",
            "variants": [{"id": f"gid://shopify/ProductVariant/{abs(hash(slug)) % 10**8}",
                          "shopifyVariantId": f"gid://shopify/ProductVariant/{abs(hash(slug)) % 10**8}",
                          "size": "20 ML", "price": price, "originalPrice": "$undefined", "inStock": avail}],
            "accords": [{"name": "Fruity"}, {"name": "Aquatic"}, {"name": "Fresh"}]}


def live_prod(brand, name, avail, price=1139, vid=None):
    slug = f"{brand}-{name}".lower().replace(" ", "-")
    return {"id": abs(hash(slug)) % 10**9, "title": f"{brand} {name}", "handle": slug,
            "body_html": f"<p>{brand} {name} — A musky, lavender and ozonic fragrance.</p>",
            "variants": [{"id": vid or abs(hash(slug)) % 10**8, "title": "20 ML", "price": f"{price}.00",
                          "compare_at_price": None, "available": avail}]}


# the cached page is wrong about KAAF (says in stock); Shopify says sold out
PAGE = [page_prod("Ahmed Al Maghribi", "KAAF Partial", True), page_prod("Rasasi", "Hawas Partial", True),
        page_prod("Lattafa", "FRESH Partial", False)]
LIVE = [live_prod("Ahmed Al Maghribi", "KAAF Partial", False), live_prod("Rasasi", "Hawas Partial", True),
        live_prod("Lattafa", "FRESH Partial", False, vid=777000)]


def rsc(data):
    return f'36:["$","$L35",null,{{"slug":"partials","initialProducts":{json.dumps(data)}}}]\n'


class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, body, ctype="application/json", code=200):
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
        u = urllib.parse.urlparse(self.path)
        with lock:
            LOG.append(u.path)
        if u.path == "/next/collections/partials":
            return self._send(rsc(PAGE), "text/x-component")
        if u.path == "/shop/collections/partial-sale/products.json":
            if MODE["live"] == "429":
                return self._send({"errors": "Too Many Requests"}, code=429)
            q = urllib.parse.parse_qs(u.query)
            return self._send({"products": LIVE if q.get("page", ["1"])[0] == "1" else []})
        if u.path == "/next/api/menu":
            return self._send({"links": []})
        if u.path.startswith("/gh/repos/"):
            return self._send({"workflow_runs": []})
        return self._send("<html>not found</html>", "text/html", 404)

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = urllib.parse.parse_qs(self.rfile.read(n).decode())
        meth = urllib.parse.urlparse(self.path).path.rsplit("/", 1)[1]
        if meth == "dispatches":
            with lock:
                LOG.append("DISPATCH")
            self.send_response(204)
            self.end_headers()
            return
        if meth == "sendMessage":
            with lock:
                SENT.append(body.get("text", [""])[0])
            return self._send({"ok": True, "result": {}})
        if meth == "getChat":
            return self._send({"ok": True, "result": {"id": 1}})
        return self._send({"ok": True, "result": []})


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
base = f"http://127.0.0.1:{srv.server_address[1]}"
threading.Thread(target=srv.serve_forever, daemon=True).start()
watch = {"wid": "np", "store": "Whiff Test", "site": f"{base}/next", "coll": "partials", "label": "partials",
         "new": "NEW PARTIAL", "every": 1, "notes": True, "kind": "next"}
if not NO_LIVE:
    watch["live"] = f"{base}/shop/collections/partial-sale"
today = int(time.time() // 86400)
state = {"hello": hashlib.sha256(b"T").hexdigest()[:12], "cover": ["np"], "w": {"np": {"items": {
    "ahmed-al-maghribi-kaaf-partial": {"t": "Ahmed Al Maghribi KAAF Partial", "a": False, "in": True, "p": 1139.0, "s": today},
    "rasasi-hawas-partial": {"t": "Rasasi Hawas Partial", "a": True, "in": True, "p": 1139.0, "s": today},
    "lattafa-fresh-partial": {"t": "Lattafa FRESH Partial", "a": False, "in": True, "p": 1139.0, "s": today}},
    "learnt": True, "n": 3}}}
SF = "/tmp/pf_live.json"
json.dump(state, open(SF, "w"))


def run(secs, during=None, extra=None):
    for f in ("/tmp/pf_live.stop", "/tmp/pf_live.done"):
        if os.path.exists(f):
            os.remove(f)
    env = {**os.environ, "PERFUME_WATCHES": json.dumps([watch]), "PERFUME_MAX_RUN_S": str(secs), "PERFUME_STATE": SF,
           "PERFUME_STATE_BRANCH": "", "PERFUME_BOT_TOKEN": "T", "PERFUME_CHAT_ID": "1", "TG_BASE": base,
           "PERFUME_IP_URL": "", "PERFUME_FAST": "np", "PERFUME_GUARD_S": "1", "PERFUME_SALES_FIRST_S": "999",
           "PERFUME_CHAIN": "0", "PERFUME_SEND_GAP_S": "0.05", "PERFUME_STOP": "/tmp/pf_live.stop",
           "PERFUME_DONE": "/tmp/pf_live.done", "GITHUB_ACTIONS": "", "PERFUME_NEXT_FULL_S": "1", **(extra or {})}
    n0 = len(SENT)
    proc = subprocess.Popen([sys.executable, SRC], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if during:
        time.sleep(secs / 2)
        during()
    out = proc.communicate(timeout=secs + 40)[0]
    return SENT[n0:], out


fails = []


def check(cond, what, extra=""):
    print(("PASS " if cond else "FAIL ") + what + ("" if cond else f"  [{extra}]"))
    if not cond:
        fails.append(what)


def restock():
    with lock:
        LIVE[2]["variants"][0]["available"] = True


kaaf = lambda msgs: [m for m in msgs if "KAAF" in m]
msgs, out1 = run(8, restock)
check(not kaaf(msgs), "run 1: KAAF not announced (page says in stock, Shopify says sold out)", msgs)
fresh = [m for m in msgs if "FRESH" in m]
check(bool(fresh) and "BACK IN STOCK" in fresh[0], "run 1: a real Shopify restock is announced", msgs)
check(bool(fresh) and f"{base}/next/products/lattafa-fresh-partial" in fresh[0], "run 1: link goes to the shop's own page", fresh)
check(bool(fresh) and f"⚡ checkout: {base}/shop/cart/777000:1" in fresh[0], "run 1: one-tap checkout link", fresh)
msgs, out2 = run(5)
check(not kaaf(msgs), "run 2 (fresh start): KAAF still not announced", msgs)
MODE["live"] = "429"
msgs, out3 = run(6, extra={"PERFUME_CHAIN": "1", "GH_API": f"{base}/gh", "GITHUB_REPOSITORY": "x/y",
                           "GITHUB_TOKEN": "t", "GITHUB_RUN_ID": "1", "PERFUME_LIVE_REST_S": "1"})
check(not kaaf(msgs), "run 3 (Shopify refusing, page only): KAAF not announced", msgs)
check("live stock unreadable" in out3, "run 3: says it fell back to the cached page", out3[-600:])
check("refusing this runner" in out3 and "DISPATCH" in LOG, "run 3: hands over to a fresh runner", out3[-800:])
st = json.load(open(SF))
check(st["w"]["np"]["items"]["ahmed-al-maghribi-kaaf-partial"]["a"] is False, "KAAF stays sold out in memory",
      st["w"]["np"]["items"]["ahmed-al-maghribi-kaaf-partial"])
print("ALL PASS" if not fails else f"{len(fails)} FAILED")
sys.exit(1 if fails else 0)
