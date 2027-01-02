#!/usr/bin/env python3
"""1 Jan: Sillage added 18 decant sets one by one in 45 min, and each went out as its own
NEW DECANT message. PERFUME_NEW_DIGEST (watch=seconds) is off by default: alerts unchanged,
a shadow log only. When set, that list's new items wait for the window and go out as one."""
import importlib.util, io, os, sys, contextlib

os.environ["FLEXY_API"] = "http://127.0.0.1:9"      # never the real one

SRC = sys.argv[1] if len(sys.argv) > 1 else "/home/claude/bothw/perfume.py"


def load(digest=None, shadow=None):
    for k in ("PERFUME_WATCHES", "PERFUME_NEW_DIGEST", "PERFUME_NEW_DIGEST_SHADOW"):
        os.environ.pop(k, None)
    if digest is not None:
        os.environ["PERFUME_NEW_DIGEST"] = digest
    if shadow is not None:
        os.environ["PERFUME_NEW_DIGEST_SHADOW"] = shadow
    spec = importlib.util.spec_from_file_location("perfume_under_test", SRC)
    pf = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pf)
    return pf


def prod(i, av=True):
    return {"id": f"set-{i}", "title": f"Best of House {i} (5-Pack)", "handle": f"set-{i}", "body_html": "x" * 500,
            "variants": [{"id": 100 + i, "title": "Default Title", "price": "1499", "available": av, "sku": "s"}]}


def run(pf):
    w = next(x for x in pf.WATCHES if x["id"] == "sillage-decants")
    st, out, sent = {"w": {}}, io.StringIO(), []
    pf.send = lambda st, text, preview=False: sent.append(text)
    pf.flexy_later = lambda *a: None
    t = 1_000_000.0
    with contextlib.redirect_stdout(out):
        base = [prod(0)]
        pf.check(st, w, t, got=(base, ""))                       # learn
        for dt, n in [(60, 1), (120, 2), (300, 4), (1000, 4), (2000, 5)]:     # sets 1..5 listed over time
            rows = base + [prod(i) for i in range(1, n + 1)]
            ev, _ = pf.check(st, w, t + dt, got=(rows, ""))
            if ev:
                pf.deliver(st, w, ev, t + dt)
            if hasattr(pf, "digest_flush"):
                pf.digest_flush(st, t + dt + 1)
        if hasattr(pf, "digest_flush"):
            pf.digest_flush(st, t + 5000)
    return sent, out.getvalue()


pf = load()
assert hasattr(pf, "digest_flush"), "no new-item digest"
assert pf.DIGEST == {}, "digest must be off by default"
sent, log = run(pf)
assert len(sent) == 5 and all("NEW DECANT" in s for s in sent), sent
assert log.count("shadow: sillage-decants: new-digest would fold") == 2, log

pf = load("sillage-decants=900", "")
sent, log = run(pf)
assert len(sent) == 2, sent
assert "4 new in Sillage decants" in sent[0] and all(f"House {i}" in sent[0] for i in range(1, 5)), sent[0]
assert sent[1].startswith("🧴 NEW DECANT") and "House 5" in sent[1], sent[1]
assert "shadow" not in log

st = {"digest": {"sillage-decants": {"t": 0, "ev": [["new", "k", {"title": "Left Over", "handle": "lo"},
                                                          [{"id": 1, "price": "9", "available": True}]]]}}}
pf = load()
got = []
pf.send = lambda st, text, preview=False: got.append(text)
pf.digest_flush(st, 10)
assert len(got) == 1 and "Left Over" in got[0] and not st["digest"], got      # sent once the digest is off
print("ALL PASS")
