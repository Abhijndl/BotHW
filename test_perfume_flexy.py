#!/usr/bin/env python3
"""24 Dec: Whiff Culture's own Buy Now opens a FlexyPe checkout; the bot's ⚡ link opens Shopify's.
PERFUME_FLEXY is off by default: the alert is unchanged, and the bot only makes the link after sending
and logs if it works. When 1, the sent alert is edited to add it. The log is public, so never the link."""
import contextlib, http.server, importlib.util, io, json, os, sys, threading, time, urllib.parse

SRC = sys.argv[1] if len(sys.argv) > 1 else "/home/claude/bothw/perfume.py"
SID = "0a1b2c3d-1111-4222-8333-444455556666"
CALLS, MODE, TITLE_OF = [], {}, {}     # TITLE_OF: message id → the perfume in it
lock = threading.Lock()
fails = 0


class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, d, code=200):
        b = json.dumps(d).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        path = urllib.parse.urlparse(self.path).path
        with lock:
            CALLS.append(("session", path, None))
        if path != f"/fx/v1/public/session/{SID}":
            return self._send({"message": "Invalid session"}, 401)
        self._send({"status": "success", "data": {
            "id": SID, "items": [{"title": "x", "variant_id": MODE.get("holds", 555), "quantity": 1,
                                  "out_of_stock": MODE.get("gone", False)}] + MODE.get("gift", []),
            "pricing": {"total_payable": MODE.get("total", 1139)}}})

    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode()
        path = urllib.parse.urlparse(self.path).path
        if path == "/whiff/api/checkout":
            time.sleep(MODE.get("slow", 0))
            with lock:
                CALLS.append(("checkout", path, json.loads(raw)))
            if MODE.get("site") == "429":
                return self._send({"error": "Too many requests"}, 429)
            if MODE.get("site") == "error":
                return self._send({"error": f"Session {SID} failed"}, 500)
            return self._send({"success": True, "checkoutUrl": f"https://checkout.flexype.in/?session={SID}",
                               "sessionId": SID, "provider": MODE.get("provider", "flexype")})
        _, bot, meth = path.rsplit("/", 2)
        q = {k: v[0] for k, v in urllib.parse.parse_qs(raw).items()}
        with lock:
            CALLS.append((meth, bot, q))
            n = len(CALLS)
        if meth == "sendMessage" and bot in MODE.get("down", ()):
            return self._send({"ok": False, "error_code": 403, "description": "Forbidden"}, 403)
        if meth == "editMessageText" and MODE.pop("busy", None):
            return self._send({"ok": False, "error_code": 429, "parameters": {"retry_after": 1}}, 429)
        if meth == "sendMessage":
            TITLE_OF[str(1000 + n)] = q["text"].split("\n")[1]
        self._send({"ok": True, "result": {"message_id": 1000 + n}})


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{srv.server_port}"
os.environ.update({"PERFUME_BOT_TOKEN": "111:perfume", "PERFUME_CHAT_ID": "42", "TELEGRAM_BOT_TOKEN": "222:hw",
                   "TELEGRAM_CHAT_ID": "43", "TG_BASE": f"{BASE}/tg", "FLEXY_API": f"{BASE}/fx",
                   "PERFUME_SEND_GAP_S": "0", "PERFUME_CODES": ""})
os.environ.pop("PERFUME_WATCHES", None)


def load(flexy=None):
    os.environ.pop("PERFUME_FLEXY", None)
    if flexy is not None:
        os.environ["PERFUME_FLEXY"] = flexy
    spec = importlib.util.spec_from_file_location("perfume_under_test", SRC)
    pf = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pf)
    return pf


V = {"id": 555, "title": "20 ML", "price": "1139.00", "available": True}
P = {"id": "kaaf-partial", "handle": "kaaf-partial", "title": "Ahmed Al Maghribi KAAF Partial",
     "url": f"{BASE}/whiff/products/kaaf-partial"}


def run(pf, vs=(V,), whiff=True, n=1, **mode):
    """Deliver n alerts; returns (seconds deliver took, calls, log)."""
    CALLS.clear()
    MODE.clear()
    MODE.update(mode)
    w = (pf.W("whiff-partials", "Whiff Culture", f"{BASE}/whiff", "partial-bottles", "partials", "NEW PARTIAL", 2,
              kind="next", live=f"{BASE}/shop/collections/partial-sale") if whiff else
         pf.W("scentoria-partials", "Scentoria", f"{BASE}/scentoria", "partials", "partials", "NEW PARTIAL", 15))
    ev = [("new", f"k{i}", dict(P, title=P["title"] + (f" {i}" if n > 1 else "")), list(vs)) for i in range(n)]
    st, out, t = {"w": {}}, io.StringIO(), time.time()
    with contextlib.redirect_stdout(out):
        pf.deliver(st, w, ev, t)
        took = time.time() - t
        for th in threading.enumerate():
            if th.name == "flexy":
                th.join(10)
    return took, list(CALLS), out.getvalue()


def check(name, cond, extra=""):
    global fails
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  [{str(extra)[:600]}]"))
    fails += 0 if cond else 1


def of(calls, meth):
    return [c for c in calls if c[0] == meth]


pf = load()
plain = pf.alert_text(pf.W("whiff-partials", "Whiff Culture", f"{BASE}/whiff", "partial-bottles", "partials",
                           "NEW PARTIAL", 2, kind="next", live=f"{BASE}/shop/collections/partial-sale"),
                      "new", P, [V])
LINK = f"{BASE}/whiff/products/kaaf-partial?flx_s={SID}"

# off: same alert, link only tried and logged
took, calls, log = run(pf, slow=1.5)
sent = of(calls, "sendMessage")
check("off by default", getattr(pf, "FLEXY", None) is False)
check("off: the alert is the usual one and is never edited",
      [c[2]["text"] for c in sent] == [plain] and "flx_s" not in plain and not of(calls, "editMessageText"), calls)
check("the alert goes out first and isn't held up by a slow site",
      took < 1 and [c[0] for c in calls if c[0] in ("sendMessage", "checkout")] == ["sendMessage", "checkout"],
      (took, calls))
body = (of(calls, "checkout") or [(0, 0, {})])[0][2]
check("asks for the one bottle, like the site's Buy Now",
      body.get("returnUrl") == f"{BASE}/whiff/cart" and body.get("items") == [
          {"slug": "kaaf-partial", "name": "Ahmed Al Maghribi KAAF Partial", "size": "20 ML", "price": 1139.0,
           "quantity": 1, "shopifyVariantId": "gid://shopify/ProductVariant/555"}], body)
check("logs that it works, with the price", "shadow: FlexyPe link works (" in log and "₹1,139)" in log, log)
check("the public log never has the link", SID not in log and "flx_s" not in log, log)

NO = "whiff-partials: shadow: no FlexyPe link ("

# off: what doesn't work is logged as such
_, calls, log = run(pf, total=1238)
check("a different total is pointed out", "₹1,238, alert said ₹1,139" in log, log)
_, calls, log = run(pf, holds=556)
check("a checkout holding something else doesn't count", NO in log and "it opened without this bottle)" in log, log)
# the first live alerts, 24 Dec 04:58: a free vial came with the JPG testers (orders over Rs 5,000)
_, calls, log = run(pf, gift=[{"title": "Middle Eastern Perfume Vial", "variant_id": 777, "quantity": 1,
                               "item_price": 159, "total_price": 0, "out_of_stock": False}])
check("a free gift beside the bottle is fine", "shadow: FlexyPe link works (" in log and "₹1,139)" in log, log)
_, calls, log = run(pf, gone=True)
check("sold out there: no link", NO in log and "sold out there already)" in log, log)
_, calls, log = run(pf, provider="shopify")
check("the site fell back to Shopify: no link", NO in log and " s, shopify)" in log, log)
_, calls, log = run(pf, site="error")
check("ids in an error text are hidden", NO in log and "Session … failed)" in log and SID not in log, log)

# only for one Whiff Culture bottle at a time
_, calls, log = run(pf, whiff=False)
check("other stores: never asked", not of(calls, "checkout") and len(of(calls, "sendMessage")) == 1, calls)
_, calls, log = run(pf, vs=(V, dict(V, id=556, title="50 ML")))
check("two sizes: no guessing", not of(calls, "checkout"), calls)
_, calls, log = run(pf, n=6)
check("one message listing many: not asked", not of(calls, "checkout") and len(of(calls, "sendMessage")) == 1, calls)

# a refusal rests it, the alerts carry on
_, calls, log = run(pf, site="429")
check("refused: logged", NO in log and "Too many requests)" in log, log)
_, calls, log = run(pf)
check("refused: rests, alerts still go", not of(calls, "checkout") and len(of(calls, "sendMessage")) == 1, calls)

# on: the alert that was sent gets the link added
pf = load("1")
took, calls, log = run(pf, slow=1.5, busy=True)
sent, edits = of(calls, "sendMessage"), of(calls, "editMessageText")
check("on: the first message is the usual one, at once", took < 1 and [c[2]["text"] for c in sent] == [plain], calls)
want = plain.replace("⚡ checkout:", f"⚡ FlexyPe checkout: {LINK}\n⚡ Cashfree or Razorpay checkout:")
check("on: then it's edited to hold both checkouts (Telegram busy once)",
      len(edits) == 2 and edits[-1][2].get("text") == want and edits[-1][2].get("chat_id") == "42"
      and edits[-1][2].get("message_id", "").startswith("10") and edits[-1][1] == "bot111:perfume", (edits, want))
check("on: logged without the link", "whiff-partials: FlexyPe link added (" in log and SID not in log, log)
_, calls, log = run(pf, n=3)
sent, edits = of(calls, "sendMessage"), of(calls, "editMessageText")
check("on: with several alerts, each link lands in its own message",
      len(sent) == 3 and sorted(c[2]["text"].split("\n")[1] for c in edits) == [f"{P['title']} {i}" for i in range(3)]
      and len({c[2]["message_id"] for c in edits}) == 3
      and all(TITLE_OF[c[2]["message_id"]] == c[2]["text"].split("\n")[1] for c in edits), (sent, edits))
_, calls, log = run(pf, site="error")
check("on: no link, no edit, the alert stays", len(of(calls, "sendMessage")) == 1 and not of(calls, "editMessageText")
      and "whiff-partials: no FlexyPe link (" in log, (calls, log))
_, calls, log = run(pf, down=("bot111:perfume",))
edits = of(calls, "editMessageText")
check("on: edits with the bot that delivered it", len(edits) == 1 and edits[0][1] == "bot222:hw"
      and edits[0][2]["chat_id"] == "43", calls)

print("ALL PASS" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
