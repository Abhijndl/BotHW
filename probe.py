#!/usr/bin/env python3
"""FlexyPe v2 SDK: short excerpts around how a Buy Now session is created."""
import re, urllib.request
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
js = urllib.request.urlopen(urllib.request.Request("https://static.flexype.in/scripts/flexype-v2.min.js",
                                                   headers={"User-Agent": UA}), timeout=20).read().decode()
print("sdk", len(js))
seen = []
def show(label, pat, before, after, most):
    for m in list(re.finditer(pat, js))[:most]:
        if any(abs(m.start() - s) < 200 for s in seen):
            continue
        seen.append(m.start())
        print(f"--- {label} @{m.start()}: " + js[max(0, m.start() - before):m.end() + after].replace("\n", " "))
show("session post", r"/v1/public/session", 300, 200, 3)
show("caller", r"[^\w$]Vr\(", 1500, 500, 4)
show("shop_domain", r"shop_domain:", 400, 500, 4)
show("flx_s", r"flx_s", 400, 400, 2)
