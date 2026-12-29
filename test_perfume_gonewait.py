#!/usr/bin/env python3
"""A gone (404) page is rechecked every few minutes, not every 30 s (22 Dec: Scentira clearance, 2,798 failed reads)."""
import contextlib, importlib.util, io, json, os, sys, tempfile

os.environ["FLEXY_API"] = "http://127.0.0.1:9"      # never the real one

PATH = sys.argv[1] if len(sys.argv) > 1 else "/home/claude/bothw/perfume.py"
tmp = tempfile.mkdtemp()
os.environ.update({
    "PERFUME_WATCHES": json.dumps([
        {"wid": "t-gone", "store": "Gone", "site": "https://gone.test", "coll": "clearance", "label": "clearance",
         "new": "NEW", "every": 0.2},
        {"wid": "t-ok", "store": "Ok", "site": "https://ok.test", "coll": "sale", "label": "sale",
         "new": "NEW", "every": 0.2}]),
    "PERFUME_MAX_RUN_S": "3", "PERFUME_FAST": "", "PERFUME_CHAIN": "0", "PERFUME_STATE_BRANCH": "",
    "PERFUME_STATE": os.path.join(tmp, "s.json"), "PERFUME_STOP": os.path.join(tmp, "stop"),
    "PERFUME_DONE": os.path.join(tmp, "done"), "PERFUME_SALES_FIRST_S": "999",
})
for k in ("PERFUME_GONE_EVERY_S", "PERFUME_BOT_TOKEN", "TELEGRAM_BOT_TOKEN"):
    os.environ.pop(k, None)
spec = importlib.util.spec_from_file_location("pf", PATH)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

asked = {"gone": 0, "ok": 0}
one = [{"id": 1, "title": "A", "variants": [{"id": 11, "available": True, "price": "10"}]}]


def get(url, *a, **k):
    if "gone.test" in url:
        if "/products.json" in url:
            asked["gone"] += 1
            return 200, json.dumps({"products": []})
        return 404, ""
    if "/products.json" in url:
        asked["ok"] += 1
        return 200, json.dumps({"products": one})
    return 404, ""


m.get = get
for f in ("pull", "final_push"):
    setattr(m, f, lambda *a, **k: True)
for f in ("push", "queue_next", "runner_address", "greet", "send"):
    setattr(m, f, lambda *a, **k: None)
with contextlib.redirect_stdout(io.StringIO()):
    m.main()

fails = 0
if asked["gone"] > 2:
    print("FAIL a gone page should wait before its next read:", asked["gone"], "reads in 3 s"); fails += 1
if asked["ok"] < 5:
    print("FAIL other lists keep their pace:", asked["ok"]); fails += 1
print("ok: gone page waits; other lists keep their pace" if not fails else f"{fails} FAIL")
sys.exit(1 if fails else 0)
