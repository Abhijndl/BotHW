#!/usr/bin/env python3
"""Whiff Culture's new site: the Next.js reader, against a fake store and a fake Telegram."""
import email.utils, hashlib, http.server, json, os, subprocess, sys, threading, time, urllib.parse

os.environ["FLEXY_API"] = "http://127.0.0.1:9"      # never the real one

LOG = []
SENT = []
SENT_T = []
VER = {"t": time.time() - 3000}                                               # partials: Date = when it was made
VER["date"] = email.utils.formatdate(VER["t"], usegmt=True)
HT = {"t": time.time() - 2000}                                                # testers: Date is now, Age counts up
LAG = {"on": False, "h": 0, "g": 0, "old": None, "date": None, "served": 0}     # a lagging cache sends the old page now and then
lock = threading.Lock()


def prod(pid, brand, name, avail, price=939, size="20 ML", was="$undefined"):
    return {"id": name.lower().replace(" ", "-"), "shopifyId": f"gid://shopify/Product/{pid}",
            "slug": f"{brand}-{name}".lower().replace(" ", "-"), "name": name, "brand": brand,
            "perfumer": "$undefined", "description": "",
            "variants": [{"id": f"gid://shopify/ProductVariant/{pid}0", "shopifyVariantId": f"gid://shopify/ProductVariant/{pid}0",
                          "size": size, "price": price, "originalPrice": was, "inStock": avail, "isPopular": True}],
            "accords": [{"name": "Smoky Incense", "color": "#78350F"}, {"name": "Woody"}, {"name": "Aromatic"},
                        {"name": "Amber"}]}


MENU = [{"label": "Partial Bottles", "href": "/collections/partials"}, {"label": "Tester Bottles", "href": "/collections/htmlonly"},
        {"label": "Shop All Fragrances", "href": "/collections/all"}, {"label": "New Arrivals", "href": "/new-arrivals"}]
DATA = {
    "bf-week": [prod(3001, "Afnan", "9PM", True, 1999, "100 ML", 2999), prod(3002, "Armaf", "CDNIM", True, 1799)],
    "partials": [prod(1001, "Afnan", "OLD ONE Partial", True), prod(1002, "Lattafa", "SOLD Partial", True, 1039),
                 prod(1003, "Rayhaan", "NOCTURNO ELIXIR Partial", True), prod(1004, "Armaf", "GONE Partial", False)],
    "htmlonly": [prod(2001, "Dior", "Sauvage Tester", True, 5200), prod(2002, "Creed", "Aventus Tester", True, 9900, "100 ML", 14500)],
}


def rsc(slug, data=None):
    ps = json.dumps(data if data is not None else DATA[slug])
    return (f'1:I[7121,[],"LoadingBoundaryProvider"]\n35:I[237,["static/chunks/x.js"],"CollectionClient"]\n'
            f'36:["$","$L35",null,{{"slug":"{slug}","initialProducts":{ps}}}]\n')


def html(slug):
    text = rsc(slug)
    cut = len(text) // 2                       # split across two pushes, as the real site does
    pushes = "".join(f'<script>self.__next_f.push([1,{json.dumps(part)}])</script>' for part in (text[:cut], text[cut:]))
    return f"<!DOCTYPE html><html><head></head><body><div>Loading collection...</div>{pushes}</body></html>"


class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def date_time_string(self, timestamp=None):
        return getattr(self, "_date", None) or super().date_time_string(timestamp)

    def _cache(self, path, head=False):
        self._lag = False
        if path.endswith("/partials"):
            self._date, self._age = VER["date"], int(time.time() - VER["t"])
            if LAG["on"]:
                LAG["h" if head else "g"] += 1
                if (LAG["h"] % 3 == 0) if head else (LAG["g"] % 2 == 0):
                    self._lag, self._date, self._age = True, LAG["date"], 1
        else:
            self._date, self._age = None, int(time.time() - HT["t"])

    def do_HEAD(self):
        u = urllib.parse.urlparse(self.path)
        with lock:
            LOG.append(("HEAD " + u.path, u.query, self.headers.get("RSC")))
            self._cache(u.path, head=True)
        self.send_response(200 if u.path.startswith("/next/collections/") else 404)
        self.send_header("Content-Type", "text/x-component")
        self.send_header("Age", str(self._age))
        self.end_headers()

    def _send(self, body, ctype="application/json", code=200):
        b = body.encode() if isinstance(body, str) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        if getattr(self, "_age", None) is not None:
            self.send_header("Age", str(self._age))
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        with lock:
            LOG.append((u.path, u.query, self.headers.get("RSC")))
            if u.path.startswith("/next/collections/"):
                self._cache(u.path)
        if u.path == "/next/collections/partials":
            if self._lag:
                with lock:
                    LAG["served"] += 1
                return self._send(rsc("partials", LAG["old"]), "text/x-component")
            if self.headers.get("RSC") == "1":
                return self._send(rsc("partials"), "text/x-component")
            return self._send(html("partials"), "text/html")
        if u.path == "/next/collections/htmlonly":
            return self._send(html("htmlonly"), "text/html")
        if u.path == "/next/collections/bf-week":
            return self._send(rsc("bf-week"), "text/x-component")
        if u.path == "/next/api/menu":
            with lock:
                return self._send({"links": list(MENU)})
        return self._send("<html>not found</html>", "text/html", 404)

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = urllib.parse.parse_qs(self.rfile.read(n).decode())
        meth = urllib.parse.urlparse(self.path).path.rsplit("/", 1)[1]
        if meth == "sendMessage":
            with lock:
                SENT.append(body.get("text", [""])[0])
                SENT_T.append((time.time(), body.get("text", [""])[0]))
            return self._send({"ok": True, "result": {}})
        if meth == "getChat":
            return self._send({"ok": True, "result": {"id": 1}})
        return self._send({"ok": True, "result": []})


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
port = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{port}"
watches = [
    {"wid": "np", "store": "Next Store", "site": f"{base}/next", "coll": "partials", "label": "partials",
     "new": "NEW PARTIAL", "every": 1, "notes": True, "kind": "next"},
    {"wid": "nh", "store": "Next Store", "site": f"{base}/next", "coll": "htmlonly", "label": "testers",
     "new": "NEW TESTER", "every": 1, "notes": True, "kind": "next"},
]
now = time.time()
today = int(now // 86400)
state = {"hello": hashlib.sha256(b"T").hexdigest()[:12], "cover": ["np", "nh"], "w": {
    "np": {"items": {"1001": {"t": "Afnan OLD ONE Partial", "a": True, "in": True, "p": 939.0, "s": today},
                     "1002": {"t": "Lattafa SOLD Partial", "a": False, "in": True, "p": 1039.0, "s": today},
                     "1004": {"t": "Armaf GONE Partial", "a": False, "in": True, "p": 939.0, "s": today}},
           "learnt": True, "n": 3, "fail_since": now - 10000, "fail_warned": True},
    "nh": {"items": {"2001": {"t": "Dior Sauvage Tester", "a": True, "in": True, "p": 5200.0, "s": today}},
           "learnt": True, "n": 1, "fail_since": now - 10000, "fail_warned": True}}}
with open("/tmp/pf_next.json", "w") as f:
    json.dump(state, f)
for f in ("/tmp/pf_next.stop", "/tmp/pf_next.done"):
    if os.path.exists(f):
        os.remove(f)
env = {**os.environ, "PERFUME_WATCHES": json.dumps(watches), "PERFUME_MAX_RUN_S": "14", "PERFUME_NEXT_FULL_S": "5", "PERFUME_STATE": "/tmp/pf_next.json",
       "PERFUME_STATE_BRANCH": "", "PERFUME_BOT_TOKEN": "T", "PERFUME_CHAT_ID": "1", "TG_BASE": base,
       "PERFUME_IP_URL": "", "PERFUME_FAST": "np", "PERFUME_GUARD_S": "1", "PERFUME_SALES_FIRST_S": "1", "PERFUME_SALES_EVERY_S": "3",
       "PERFUME_CHAIN": "0", "PERFUME_SEND_GAP_S": "0.05", "PERFUME_STOP": "/tmp/pf_next.stop",
       "PERFUME_DONE": "/tmp/pf_next.done", "GITHUB_ACTIONS": ""}
proc = subprocess.Popen([sys.executable, sys.argv[1] if len(sys.argv) > 1 else "/home/claude/bothw/perfume.py"],
                        env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
t0 = time.time()
time.sleep(6)
with lock:                       # a new partial, one sells out, and the site remakes the page
    LAG.update(on=True, old=json.loads(json.dumps(DATA["partials"])), date=VER["date"])
    DATA["partials"].append(prod(1005, "Lattafa", "FRESH DROP Partial", True, 1149))
    DATA["partials"][1]["variants"][0]["inStock"] = False
    VER["t"] = time.time()
    VER["date"] = email.utils.formatdate(VER["t"], usegmt=True)
    DATA["htmlonly"].append(prod(2003, "Tom Ford", "Oud Wood Tester", True, 8900))
    HT["t"] = time.time()
    t_drop = time.time()
    MENU.append({"label": "Black Friday Week", "href": "/collections/bf-week", "badge": "Hot"})
out = proc.communicate(timeout=60)[0]
print(out[-2500:])
st = json.load(open("/tmp/pf_next.json"))
fails = []


def check(cond, what):
    print(("PASS " if cond else "FAIL ") + what)
    if not cond:
        fails.append(what)


oks = [m for m in SENT if m.startswith("✅")]
check(oks == ["✅ Next Store can be read again."], f"one all-clear for the store: {oks}")
new_p = [m for m in SENT if m.startswith("🧴 NEW PARTIAL") and "NOCTURNO" in m]
check(len(new_p) == 1, f"one new partial alert: {len(new_p)}")
check(bool(new_p) and new_p[0] == ("🧴 NEW PARTIAL · Next Store\nRayhaan NOCTURNO ELIXIR Partial\n"
                                   "20 ML · ₹939 · smoky incense, woody, aromatic\n"
                                   f"{base}/next/products/rayhaan-nocturno-elixir-partial"), f"alert text: {new_p[:1]}")
back = [m for m in SENT if m.startswith("🧴 BACK IN STOCK")]
check(len(back) == 1 and "Lattafa SOLD Partial" in back[0] and "₹1,039" in back[0], f"one back-in-stock: {back}")
check(LAG["served"] >= 1 and "np: the site sent an older copy of this page" in out,
      f"older copies sent {LAG['served']} time(s) and set aside")
check(st["w"]["np"]["items"]["1002"]["a"] is False, "the partial that sold out stays sold out")
tester = [m for m in SENT if m.startswith("🧴 NEW TESTER") and "Creed" in m]
check(len(tester) == 1 and "Creed Aventus Tester" in tester[0] and "100 ML · ₹9,900 (was ₹14,500, −32%)" in tester[0],
      f"tester from the full page: {tester}")
check(not any("OLD ONE" in m or "GONE Partial" in m or "Sauvage" in m for m in SENT), "nothing old or sold out announced")
check(not any(m.startswith(("🧴 Perfume watcher", "✅ Connected")) for m in SENT), "no greeting")
drop = [m for m in SENT if "FRESH DROP" in m]
check(len(drop) == 1 and drop[0].startswith("🧴 NEW PARTIAL") and "₹1,149" in drop[0], f"the new drop announced once: {drop}")
lag = [t - t_drop for t, m in SENT_T if "FRESH DROP" in m]
check(bool(lag) and lag[0] < 2.5, f"announced {lag[0] if lag else None:.1f} s after the site remade the page")
with lock:
    gets = [t for t, (p, q, r) in zip(range(len(LOG)), LOG) if p == "/next/collections/partials"]
    heads = [1 for p, q, r in LOG if p == "HEAD /next/collections/partials"]
check(len(heads) >= 5, f"version checks with HEAD: {len(heads)}")
check(2 <= len(gets) <= 5, f"page downloaded only on change or every NEXT_FULL: {len(gets)} downloads")
check(out.count("np: the site remade this page") == 1, f"partials remake logged once: {out.count('np: the site remade this page')}")
check(out.count("nh: the site remade this page") == 1, f"testers remake logged once: {out.count('nh: the site remade this page')}")
with lock:
    nh_gets = sum(1 for p, q, r in LOG if p == "/next/collections/htmlonly")
    nh_heads = sum(1 for p, q, r in LOG if p == "HEAD /next/collections/htmlonly")
check(nh_heads >= 5 and 2 <= nh_gets <= 5, f"page with a moving Date: {nh_heads} checks, {nh_gets} downloads")
oud = [m for m in SENT if "Oud Wood Tester" in m]
check(len(oud) == 1 and oud[0].startswith("🧴 NEW TESTER"), f"new tester after the testers page was remade: {oud}")
check(st["w"]["np"]["items"]["1003"]["a"] is True and st["w"]["np"]["items"]["1004"]["a"] is False, "memory kept by shopify id")
check(not st["w"]["np"].get("fail_warned") and not st["w"]["nh"].get("fail_warned"), "failure marks cleared")
with lock:
    paths = list(LOG)
check(not any(p.endswith(".json") for p, _, _ in paths), "no old Shopify json reads")
check(sum(1 for p, _, _ in paths if p == "/next/api/menu") >= 3, "sales check reads the menu")
bf = [m for m in SENT if m.startswith("🏷️")]
check(bf == [f"🏷️ NEW SALE · Next Store\n• Black Friday Week — 2 items\n  {base}/next/collections/bf-week"], f"new sale from the menu: {bf}")
check(st.get("sales", {}).get(f"127.0.0.1:{port}") == {"bf-week": 2}, f"sales memory: {st.get('sales')}")
check(all(q == "" for p, q, _ in paths if p.startswith("/next/")), "no cache-busting query on the site")
check(all(r == "1" for p, _, r in paths if p == "/next/collections/partials"), "RSC header sent")
reads = sum(1 for p, _, _ in paths if p in ("/next/collections/partials", "HEAD /next/collections/partials"))
check(reads >= 8, f"fast lane kept checking the partials: {reads}")
check(all(r == "1" for p, _, r in paths if p == "HEAD /next/collections/partials"), "RSC header on HEAD too")
print("SENT:", json.dumps(SENT, ensure_ascii=False, indent=1))
print("ALL PASS" if not fails else f"{len(fails)} FAILED")
srv.shutdown()
