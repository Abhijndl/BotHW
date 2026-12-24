#!/usr/bin/env python3
"""Helpers for the FlexyPe trial: 'seed' makes one in-stock bottle per Whiff list look sold out in a copy of the
memory, 'tg' is a stand-in Telegram that prints what it's sent, with checkout ids masked."""
import http.server, json, re, sys, urllib.parse, urllib.request

if sys.argv[1] == "seed":
    SHOP = "https://0dzeak-1m.myshopify.com/collections"
    st = json.load(open("seed.json"))
    said = {k.split("|", 1)[1] for k in st.get("sent", {})}
    for wid, coll in (("whiff-partials", "partial-sale"), ("whiff-flash", "flash-sale"), ("whiff-testers", "testers")):
        items, live, page = st["w"].get(wid, {}).get("items", {}), {}, 1
        while True:
            req = urllib.request.Request(f"{SHOP}/{coll}/products.json?limit=250&page={page}",
                                         headers={"User-Agent": "Mozilla/5.0"})
            got = json.loads(urllib.request.urlopen(req, timeout=30).read())["products"]
            live.update({p["handle"]: [v for v in p["variants"] if v["available"]] for p in got})
            page += 1
            if len(got) < 250:
                break
        on = {k for k, it in items.items() if it.get("a")}
        print(f"{wid}: memory says {len(on)} in stock; the shop lists {len(live)}, {sum(map(bool, live.values()))} in stock; "
              f"{len(on - set(live))} the memory calls in stock are no longer listed")
        pick = next((k for k, vs in live.items() if len(vs) == 1 and k in on and k not in said), None)
        if pick:
            items[pick]["a"] = False
            items[pick].pop("al", None)
        print("  made to look sold out:", items[pick]["t"] if pick else None)
    json.dump(st, open("seed.json", "w"))
else:
    n = [0]

    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_POST(self):
            q = urllib.parse.parse_qs(self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode())
            meth = self.path.rsplit("/", 1)[1]
            n[0] += 1
            if meth in ("sendMessage", "editMessageText"):
                text = re.sub(r"flx_s=[\w-]+", "flx_s=<masked>", q["text"][0])
                print(f"--- TELEGRAM {meth} {q.get('message_id', [''])[0]}\n{text}", flush=True)
            b = json.dumps({"ok": True, "result": [] if meth == "getUpdates" else {"message_id": n[0]}}).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)
    http.server.ThreadingHTTPServer(("127.0.0.1", 8099), H).serve_forever()
