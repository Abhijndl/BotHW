#!/usr/bin/env python3
"""23 Dec 20:00 UTC: Afnan 9PM Night Out Partial sold out, read in stock once 4 s later (alert sent),
then sold out again 4 s after that; same on 19 Dec (Khamrah Qahwa). PERFUME_BACK_CONFIRM_S is off by
default (alerts unchanged, shadow log only); when set, a back that soon after the sell-out needs a
second in-stock read. A real restock (JPG Scandal, back 29 s after selling out and kept) still alerts."""
import importlib.util, io, os, sys, contextlib

SRC = sys.argv[1] if len(sys.argv) > 1 else "/home/claude/bothw/perfume.py"


def load(confirm=None):
    os.environ.pop("PERFUME_WATCHES", None)
    os.environ.pop("PERFUME_BACK_CONFIRM_S", None)
    if confirm is not None:
        os.environ["PERFUME_BACK_CONFIRM_S"] = str(confirm)
    spec = importlib.util.spec_from_file_location("perfume_under_test", SRC)
    pf = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pf)
    return pf


def prods(av):
    return [{"id": "9pm", "title": "Afnan 9PM NIGHT OUT Partial", "handle": "9pm",
             "variants": [{"id": 1, "title": "10 ML", "price": "499", "available": av}]},
            {"id": "other", "title": "Other Partial", "handle": "other",
             "variants": [{"id": 2, "title": "10 ML", "price": "299", "available": True}]}]


def run(pf, reads):
    w = {"id": "t", "site": "https://x.example", "variants": None, "gone": False, "live": None}
    st, out, kinds = {"w": {}}, io.StringIO(), []
    t = 1_000_000.0
    with contextlib.redirect_stdout(out):
        pf.check(st, w, t, got=(prods(True), ""))         # learn, in stock
        for dt, av in reads:
            ev, _ = pf.check(st, w, t + dt, got=(prods(av), ""))
            kinds += [(dt, k) for k, *_ in ev]
    return kinds, out.getvalue()


# in stock, sells out (two reads), one stray in-stock read, sold out again, then a real restock later
FLICKER = [(3000, False), (3001.5, False), (3005.5, True), (3007, False), (3008.5, False),
           (9000, True), (9001.5, True)]
# sells out, comes back 29 s later and stays
REAL = [(3000, False), (3001.5, False), (3030, True), (3060, True)]

pf = load()
assert pf.BACK_CONFIRM == 0, "back-confirm must be off by default"
kinds, log = run(pf, FLICKER)
assert kinds == [(3005.5, "back"), (9000, "back")], kinds
assert log.count("shadow: back-confirm would wait") == 1, log
kinds, log = run(pf, REAL)
assert kinds == [(3030, "back")], kinds
assert "shadow: back-confirm" not in log, log

pf = load(15)
kinds, log = run(pf, FLICKER)
assert kinds == [(9000, "back")], kinds
assert "waiting for a second read" in log, log
pf = load(30)
kinds, log = run(pf, REAL)
assert kinds == [(3060, "back")], kinds
print("ok: back-confirm off by default with shadow log; on, a one-read flicker after a sell-out is held")
