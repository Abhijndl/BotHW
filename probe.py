#!/usr/bin/env python3
"""Scentira clearance: did the collection empty, or did the reader break?"""
import json, re, urllib.request
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"
S = "https://www.scentira.in"


def get(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=30) as r:
            return r.status, r.geturl(), r.read()
    except Exception as e:
        return repr(e)[:150], u, b""


for path in ("/collections/clearance/products.json?limit=250", "/collections/clearance.json",
             "/collections/clearance"):
    st, url, b = get(S + path)
    print(path, st, url, len(b))
    if path.endswith("limit=250") and b:
        try:
            ps = json.loads(b).get("products") or []
            print("  products", len(ps), "avail", sum(any(v.get("available") for v in p["variants"]) for p in ps))
            for p in ps[:5]:
                print("  ", p["title"], p.get("updated_at"))
        except ValueError:
            print("  not json")
    if path == "/collections/clearance.json" and b:
        try:
            c = json.loads(b).get("collection") or {}
            print("  ", c.get("title"), c.get("products_count"), c.get("updated_at"))
        except ValueError:
            pass
st, url, b = get(S + "/collections.json?limit=250")
try:
    cs = json.loads(b).get("collections") or []
    for c in cs:
        if re.search(r"clear|sale|offer|partial", c.get("handle", "")):
            print("coll", c["handle"], c.get("products_count"), c.get("updated_at"))
except ValueError:
    print("collections", st)
