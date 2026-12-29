#!/usr/bin/env python3
"""29 Dec: Whiff Culture became a plain Shopify theme on 27 Dec. Its old /api/checkout answers 404, so the
back-after-selling-out check got "HTTP 404" and sent every stray return; /cart/add.js on the site answers
200 (in stock) or 422 "already sold out". The cached-page fallback (Next.js RSC) also died; the site's own
/collections/<live>/products.json reads the same list when the myshopify host fails."""
import contextlib, http.server, importlib.util, io, json, os, sys, threading, urllib.parse

SRC = sys.argv[1] if len(sys.argv) > 1 else "/home/claude/bothw/perfume.py"
SHOP = {"add": "gone", "live": 200, "asked": 0}
fails = 0


def prod(av, vid=555, name="Rayhaan Aquatica Partial"):
    slug = name.lower().replace(" ", "-")
    return {"id": 1, "handle": slug, "title": name, "body_html": "",
            "variants": [{"id": vid, "title": "20 ML", "price": "959.00", "available": av}]}


class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, d, code=200, ctype="application/json"):
        b = d.encode() if isinstance(d, str) else json.dumps(d).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        path = urllib.parse.urlparse(self.path).path
        if path == "/shop/collections/partial-sale/products.json":
            if SHOP["live"] != 200:
                return self._send({"errors": "Too many requests"}, SHOP["live"])
            return self._send({"products": [prod(True), prod(True, 556, "Other Partial")]})
        if path == "/whiff/collections/partial-sale/products.json":
            return self._send({"products": [prod(True), prod(False, 556, "Other Partial")]})
        if path == "/whiff/collections/partial-bottles":        # now a theme page, not RSC
            return self._send("<!doctype html><html><head></head><body>shop</body></html>", 200, "text/html")
        self._send({}, 404)

    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length") or 0))
        path = urllib.parse.urlparse(self.path).path
        if path == "/whiff/cart/add.js":
            SHOP["asked"] += 1
            if SHOP["add"] == "gone":
                m = "The product 'Rayhaan AQUATICA Partial - 20 ML' is already sold out."
                return self._send({"status": 422, "message": m, "description": m}, 422)
            return self._send({"items": [{"id": 555, "variant_id": 555, "quantity": 1}]})
        self._send({}, 404)           # /whiff/api/checkout is gone


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{srv.server_port}"
for k in ("PERFUME_WATCHES", "PERFUME_FLEXY"):
    os.environ.pop(k, None)
os.environ["PERFUME_BACK_ASK_S"] = "60"
os.environ["FLEXY_API"] = f"{BASE}/fx"
spec = importlib.util.spec_from_file_location("perfume_under_test", SRC)
pf = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pf)
W = pf.W("whiff-partials", "Whiff Culture", f"{BASE}/whiff", "partial-bottles", "partials", "NEW PARTIAL", 2,
         kind="next", live=f"{BASE}/shop/collections/partial-sale")


def check(name, cond, extra=""):
    global fails
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  [{str(extra)[:700]}]"))
    fails += 0 if cond else 1


def run(reads, add, t0):
    SHOP.update(add=add, asked=0)
    st, ev, out = {"w": {}}, [], io.StringIO()
    with contextlib.redirect_stdout(out):
        pf.check(st, W, t0, got=([prod(True)], ""))
        for dt, av in reads:
            got, _ = pf.check(st, W, t0 + dt, got=([prod(av)], ""))
            ev += [(dt, k) for k, *_ in got]
            for th in threading.enumerate():
                if th.name == "flexy":
                    th.join(10)
    return ev, out.getvalue()


OUT = [(3000, False), (3002, False)]
ev, log = run(OUT + [(3004, True), (3006, True), (3008, True), (3010, False), (3012, False)], "gone", 1_000_000.0)
check("Aquatica back 2 s after selling out, the shop's cart says sold out: no alert", ev == [] and SHOP["asked"] >= 1,
      (ev, log))
check("... logged as not sent", "not sent: back" in log and "sold out there already" in log, log)
ev, log = run(OUT + [(3004, True), (3006, True), (3008, True)], "yes", 2_000_000.0)
check("really back (cart takes it): sent once", [k for _, k in ev] == ["back"], (ev, log))

SHOP["live"] = 429
out = io.StringIO()
with contextlib.redirect_stdout(out):
    prods, why = pf.fetch(W)
check("myshopify refuses: the site's own list is read instead", prods is not None and len(prods) == 2, (why, out.getvalue()))
check("... marked as a page read, so it can't overrule recent live stock",
      prods is not None and all(p.get("_page") for p in prods), prods)
check("... with the same handles the live reader uses",
      prods is not None and {p["id"] for p in prods} == {"rayhaan-aquatica-partial", "other-partial"}, prods)
SHOP["live"] = 200
pf._live_rest.clear()
prods, why = pf.fetch(W)
check("live works: live read as before", prods is not None and not any(p.get("_page") for p in prods), prods)

print("ALL PASS" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
