#!/usr/bin/env python3
"""Helpers for the FlexyPe trial: 'seed' makes one in-stock bottle per Whiff list look sold out in a copy of the
memory, 'tg' is a stand-in Telegram that prints what it's sent, with checkout ids masked."""
import http.server, json, re, sys, urllib.parse

if sys.argv[1] == "seed":
    st = json.load(open("seed.json"))
    for wid in ("whiff-partials", "whiff-flash", "whiff-testers"):
        items = st["w"].get(wid, {}).get("items", {})
        said = {k.split("|", 1)[1] for k in st.get("sent", {})}
        pick = next((k for k, it in items.items() if it.get("a") and k not in said), None)
        if pick:
            items[pick]["a"] = False
            items[pick].pop("al", None)
        print("made to look sold out:", wid, items[pick]["t"] if pick else None)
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
