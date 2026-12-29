#!/usr/bin/env python3
"""16 Dec: Whiff testers listed at 06:07 came 'back' 30-60 min later (Club Black EDT three times).
PERFUME_QUIET_BACK_S is off by default (alerts unchanged, shadow log only); when set it skips
a back alert that soon after the item's last alert. Sell-outs are logged."""
import importlib.util, io, os, sys, contextlib

os.environ["FLEXY_API"] = "http://127.0.0.1:9"      # never the real one

SRC = sys.argv[1] if len(sys.argv) > 1 else "/home/claude/bothw/perfume.py"


def load(quiet=None):
    os.environ.pop("PERFUME_WATCHES", None)
    os.environ.pop("PERFUME_QUIET_BACK_S", None)
    if quiet is not None:
        os.environ["PERFUME_QUIET_BACK_S"] = str(quiet)
    spec = importlib.util.spec_from_file_location("perfume_under_test", SRC)
    pf = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pf)
    return pf


def prods(av):
    return [{"id": "club-black", "title": "Mercedes Benz CLUB BLACK EDT Tester", "handle": "club-black",
             "variants": [{"id": 1, "title": "100 ML", "price": "3699", "available": av}]},
            {"id": "other", "title": "Other Tester", "handle": "other",
             "variants": [{"id": 2, "title": "100 ML", "price": "999", "available": True}]}]


def run(pf):
    w = {"id": "t", "site": "https://x.example", "variants": None, "gone": False, "live": None}
    st, out, kinds = {"w": {}}, io.StringIO(), []
    t = 1_000_000.0
    with contextlib.redirect_stdout(out):
        pf.check(st, w, t, got=(prods(True)[1:], ""))        # learn, before the tester is listed
        for dt, av in [(60, True), (300, False), (310, False), (1800, True),
                       (1900, False), (1910, False), (2000, True), (9000, False), (9010, False), (9500, True)]:
            ev, _ = pf.check(st, w, t + dt, got=(prods(av), ""))
            kinds += [(dt, k) for k, *_ in ev]
    return kinds, out.getvalue()


pf = load()
assert pf.QUIET_BACK == 0, "quiet-back must be off by default"
kinds, log = run(pf)
assert kinds == [(60, "new"), (1800, "back"), (2000, "back"), (9500, "back")], kinds
assert log.count("shadow: quiet-back would skip") == 2, log
assert "sold out: Mercedes Benz CLUB BLACK EDT Tester" in log, log

pf = load(3600)
kinds, log = run(pf)
assert kinds == [(60, "new"), (9500, "back")], kinds
assert "not sent" in log
print("ok: quiet-back off by default with shadow log; on, it skips quick repeats; sell-outs logged")
