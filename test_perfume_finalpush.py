#!/usr/bin/env python3
"""18 Dec 19:57 UTC: the end-of-run save hit 'cannot lock ref' once and the run stopped
without saving. The last save of a run is now retried."""
import contextlib, importlib.util, io, os, sys

os.environ["FLEXY_API"] = "http://127.0.0.1:9"      # never the real one

SRC = sys.argv[1] if len(sys.argv) > 1 else "/home/claude/bothw/perfume.py"
os.environ.pop("PERFUME_WATCHES", None)
os.environ["PERFUME_STATE_BRANCH"] = "perfume-state"
os.environ["PERFUME_PUSH_RETRY_S"] = "0"
spec = importlib.util.spec_from_file_location("perfume_under_test", SRC)
pf = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pf)

calls = {"push": 0}


def fake_git(args, data=None, env=None):
    if args[0] == "push":
        calls["push"] += 1
        if calls["push"] == 1:
            return 1, b"", "! [remote rejected] x -> perfume-state (cannot lock ref 'refs/heads/perfume-state')"
    return 0, b"abc123\n", ""


pf.git = fake_git
st = {"w": {}, "run": {"checks": 5}}
out = io.StringIO()
with contextlib.redirect_stdout(out):
    assert hasattr(pf, "final_push"), "no retry for the end-of-run save"
    ok = pf.final_push(st)
log = out.getvalue()
assert ok and calls["push"] == 2, (calls, log)
assert "couldn't save" in log and "saved (end of run)" in log, log

calls["push"] = 0
with contextlib.redirect_stdout(io.StringIO()):
    assert pf.final_push(st) and calls["push"] == 0      # nothing new: no push
print("ok: a failed end-of-run save is retried")
