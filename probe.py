#!/usr/bin/env python3
"""One-off: tell everyone the Hot Wheels bot alerts that it has stopped (15 Dec). Prints no ids or token."""
import json, os, re, urllib.error, urllib.request

tok = os.environ.get("TELEGRAM_BOT_TOKEN", "")
ids = [c for c in re.split(r"[\s,;]+", os.environ.get("TELEGRAM_CHAT_ID", "")) if c]
msg = "bot dead 🪾 you have exhausted your all run for this account"
ok = 0
for i, c in enumerate(ids):
    for attempt in range(2):
        try:
            req = urllib.request.Request(f"https://api.telegram.org/bot{tok}/sendMessage",
                                         data=json.dumps({"chat_id": c, "text": msg}).encode(),
                                         headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=20) as r:
                ok += json.loads(r.read()).get("ok") is True
            break
        except urllib.error.HTTPError as e:
            try:
                body = json.loads(e.read() or b"{}")
            except Exception:
                body = {}
            new = (body.get("parameters") or {}).get("migrate_to_chat_id")
            if new and attempt == 0:
                c = str(new)
                continue
            print(f"chat {i + 1}: failed {e.code} {str(body.get('description', ''))[:60]}")
            break
        except Exception as e:
            print(f"chat {i + 1}: failed {type(e).__name__}")
            break
print(f"token set: {bool(tok)}; sent to {ok}/{len(ids)} chat(s)")
