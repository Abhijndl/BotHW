#!/usr/bin/env python3
"""v18.4: one-tap FirstCry buttons, and a refused keyboard never costs an alert."""
import importlib.util, json, os, sys

os.environ.update({"TELEGRAM_BOT_TOKEN": "T", "TELEGRAM_CHAT_ID": "111", "GITHUB_ACTIONS": "",
                   "CALLMEBOT_WA_PHONE": "", "CALLMEBOT_TG_USER": "", "TG_BUTTONS": "true", "FC_COUPON": ""})
SRC = sys.argv[1] if len(sys.argv) > 1 else "/home/claude/bothw/bot.py"


def load(**env):
    os.environ.update(env)
    spec = importlib.util.spec_from_file_location("B", SRC)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


PASS = FAIL = 0


def check(name, cond, extra=""):
    global PASS, FAIL
    PASS, FAIL = (PASS + 1, FAIL) if cond else (PASS, FAIL + 1)
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  {extra}"))


B = load()
fc = {"id": "fc_21497090", "source": "firstcry", "name": "Hot Wheels Nissan Skyline GT-R (R34)"}
fast = dict(fc, id="fc_21497091", fc_fast=True)
mg = {"id": "mg_x", "source": "minifygram", "name": "Mini GT Porsche"}

kb = B.alert_buttons([fc])["inline_keyboard"]
check("FirstCry alert: 🛒 Cart link on top", kb[0][0].get("url") == "https://www.firstcry.com/cart", kb)
check("FirstCry alert: no Shortlist when the page is fine", all("Shortlist" not in b["text"] for b in kb[0]), kb)
check("FirstCry alert: mute button kept", any(b.get("callback_data") == "m:fc_21497090" for r in kb for b in r), kb)
kb = B.alert_buttons([fast])["inline_keyboard"]
# v18.8: no Shortlist link (it said Out of Stock too, 8 Dec); the alert text says how to order
check("page says Out of Stock: 🛒 Cart link", kb[0][0].get("url") == "https://www.firstcry.com/cart", kb)
kb = B.alert_buttons([mg])["inline_keyboard"]
check("other stores: no FirstCry links", all("url" not in b for r in kb for b in r), kb)

C = load(FC_COUPON="CLUB10 ")
C._FC_COUPON_OK[0] = True
kb = C.alert_buttons([fc])["inline_keyboard"]
copy = [b for b in kb[0] if "copy_text" in b]
check("FC_COUPON: copy button with the code", copy and copy[0]["copy_text"] == {"text": "CLUB10"}, kb)
C._FC_COUPON_OK[0] = False
kb = C.alert_buttons([fc])["inline_keyboard"]
check("coupon FirstCry refused this run: no copy button", not [b for b in kb[0] if "copy_text" in b], kb)

D = load(TG_BUTTONS="false", FC_COUPON="")
check("buttons off: nothing added", D.alert_buttons([fc]) is None)
os.environ["TG_BUTTONS"] = "true"


class R:
    def __init__(self, code, body):
        self.status_code, self._b, self.text, self.ok = code, body, json.dumps(body), code == 200

    def json(self):
        return self._b


sent = []


class H:
    def post(self, url, data=None, **kw):
        sent.append(dict(data))
        if "reply_markup" in data:
            return R(400, {"ok": False, "description": "Bad Request: can't parse inline keyboard button"})
        return R(200, {"ok": True})


B.http = H()
ok = B._tg_send(0, "🎯 BACK IN STOCK", B.alert_buttons([fc]))
check("keyboard refused: alert still sent, without buttons", ok and len(sent) == 2 and "reply_markup" not in sent[1], sent)

# tapping 🔕 on a one-car alert still reads "🔔 Unmute" with the link row above it
edits = []


class U:
    def post(self, url, data=None, **kw):
        m = url.rsplit("/", 1)[1]
        if m == "getUpdates":
            return R(200, {"ok": True, "result": [{"update_id": 5, "callback_query": {
                "id": "q", "from": {"id": 111}, "data": "m:fc_21497090",
                "message": {"chat": {"id": 111}, "message_id": 9, "reply_markup": B.alert_buttons([fc])}}}]})
        if m == "editMessageReplyMarkup":
            edits.append(json.loads(data["reply_markup"]))
        return R(200, {"ok": True})


B.http = U()
B._save_seen_file = lambda seen: None
B.tg_updates({"fc_21497090": {"name": fc["name"]}})
row = edits and [b for r in edits[0]["inline_keyboard"] for b in r if b.get("callback_data")]
check("tap: label is plain '🔔 Unmute' and links survive",
      row and row[0]["text"] == "🔔 Unmute" and edits[0]["inline_keyboard"][0][0].get("url"), edits)
print(f"\n{PASS} PASS, {FAIL} FAIL")
sys.exit(1 if FAIL else 0)
