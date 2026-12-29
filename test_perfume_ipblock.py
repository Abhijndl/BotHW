#!/usr/bin/env python3
"""Early hand-over when several stores refuse the runner at once (17 Dec: 5 runs lost ~1 min each)."""
import contextlib, importlib.util, io, os, sys

os.environ["FLEXY_API"] = "http://127.0.0.1:9"      # never the real one

PATH = sys.argv[1] if len(sys.argv) > 1 else "/home/claude/bothw/perfume.py"


def load(env):
    for k in ("PERFUME_IP_BLOCK_SITES", "PERFUME_WATCHES"):
        os.environ.pop(k, None)
    os.environ.update(env)
    spec = importlib.util.spec_from_file_location("pf", PATH)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def scene(m):
    # 15 s into a run: Whiff live refused once, three other Shopify stores refused twice
    sites = list(dict.fromkeys((w["site"], w["store"]) for w in m.WATCHES if w["kind"] in ("shopify", "next")))
    m._live_refused.clear()
    m._live_refused["whiff-partials"] = 1
    refused = {m.SCENTORIA: 2, m.SCENTIRA: 2, m.SILLAGE: 2, m.FHEAVEN: 1}
    return refused, sites


fails = 0
m = load({})
refused, sites = scene(m)
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    who = m.refused_by(refused, sites)
    m.refused_by(refused, sites)
if who is not None:
    print("FAIL off by default: no early hand-over", who); fails += 1
if buf.getvalue().count("shadow:") != 1:
    print("FAIL off by default: one shadow line per run", repr(buf.getvalue())); fails += 1

m = load({"PERFUME_IP_BLOCK_SITES": "3"})
refused, sites = scene(m)
if m.refused_by(refused, sites) != "3 stores are":
    print("FAIL on: hands over when 3 stores refuse together"); fails += 1
m._live_refused.clear()
if m.refused_by(refused, sites) is not None:
    print("FAIL on: Whiff still readable, no hand-over"); fails += 1
m._live_refused["whiff-partials"] = 1
if m.refused_by({m.SCENTORIA: 2, m.SCENTIRA: 1}, sites) is not None:
    print("FAIL on: one store refusing is not a blocked runner"); fails += 1

print("ok: early hand-over off by default with shadow log; on, it hands over on a wide block" if not fails else f"{fails} FAIL")
sys.exit(1 if fails else 0)
