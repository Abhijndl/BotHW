#!/usr/bin/env python3
"""31 Dec: on 30 Dec Whiff refused every runner twice (11:19-11:30, 13:38-13:53 UTC). The myshopify host said 403,
the site's own list said 429, but the dead Next.js page reader ran last and its theme page made the read
"not the usual product list". That isn't a refusal, so the watcher never backed off (485 failed reads)."""
import contextlib, http.server, importlib.util, io, json, os, sys, threading, urllib.parse

SRC = sys.argv[1] if len(sys.argv) > 1 else "/home/claude/bothw/perfume.py"
SHOP = {"live": 403, "www": 429, "page_hits": 0}
fails = 0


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
            return self._send({"errors": "no"}, SHOP["live"])
        if path == "/whiff/collections/partial-sale/products.json":
            if SHOP["www"] != 200:
                return self._send({"errors": "Too many requests"}, SHOP["www"])
            return self._send({"products": [{"id": 1, "handle": "a", "title": "A Partial",
                                             "variants": [{"id": 5, "title": "20 ML", "price": "9", "available": True}]}]})
        if path == "/whiff/collections/partial-bottles":        # a theme page, never RSC
            SHOP["page_hits"] += 1
            return self._send("<!doctype html><html><body>shop</body></html>", 200, "text/html")
        self._send({}, 404)


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{srv.server_port}"
os.environ.pop("PERFUME_WATCHES", None)
spec = importlib.util.spec_from_file_location("perfume_under_test", SRC)
pf = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pf)
W = pf.W("whiff-partials", "Whiff Culture", f"{BASE}/whiff", "partial-bottles", "partials", "NEW PARTIAL", 2,
         kind="next", live=f"{BASE}/shop/collections/partial-sale")


def check(name, cond, extra=""):
    global fails
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  [{str(extra)[:500]}]"))
    fails += 0 if cond else 1


out = io.StringIO()
with contextlib.redirect_stdout(out):
    prods, why = pf.fetch(W)
    pause, refused, st = {}, {}, {"w": {}}
    pf.handle(st, W, None, why, 1_000_000.0, pause, refused)
check("both hosts refuse: the read says HTTP 429, not 'not the usual product list'", prods is None and why == "HTTP 429",
      (why, out.getvalue()))
check("... so the store is paused (backs off)", pause.get(W["site"], 0) > 0 and refused.get(W["site"]) == 1, (pause, refused))
check("... and the dead page reader isn't asked", SHOP["page_hits"] == 0, SHOP)

pf._live_rest.clear()
SHOP["www"] = 200
prods, why = pf.fetch(W)
check("site list readable: still used as the fallback", prods is not None and len(prods) == 1 and prods[0].get("_page"),
      (prods, why))

print("ALL PASS" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
