#!/usr/bin/env python3
"""Scentira: clearance still gone? any replacement? partials vs all-partials coverage."""
import json, re, time, urllib.request
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"
S = "https://www.scentira.in"


def get(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=30) as r:
            return r.status, r.geturl(), r.read()
    except Exception as e:
        return repr(e)[:150], u, b""


for path in ("/collections/clearance.json", "/collections/clearance-sale.json", "/collections/clearance-sale-1.json"):
    st, url, b = get(S + path)
    print(path, st)
cs = []
for pg in (1, 2, 3):
    st, url, b = get(S + f"/collections.json?limit=250&page={pg}")
    try:
        got = json.loads(b).get("collections") or []
    except ValueError:
        got = []
    cs += got
    if len(got) < 250:
        break
print("collections", len(cs))
for c in cs:
    if c.get("products_count", 0) and re.search(r"clear|sale|offer|partial|deal|steal|outlet", c.get("handle", "") + " " + c.get("title", ""), re.I):
        print("coll", c["handle"], "|", c.get("title"), c.get("products_count"), c.get("updated_at"))
recent = sorted(cs, key=lambda c: c.get("updated_at") or "", reverse=True)[:12]
print("recently updated:")
for c in recent:
    print("  ", c["handle"], c.get("products_count"), c.get("updated_at"))


def allp(coll):
    out = []
    for pg in range(1, 10):
        st, url, b = get(S + f"/collections/{coll}/products.json?limit=250&page={pg}")
        try:
            ps = json.loads(b)["products"]
        except Exception:
            print(coll, "page", pg, st)
            break
        out += ps
        if len(ps) < 250:
            break
        time.sleep(1)
    return out


rx = re.compile(r"\bpartial\b", re.I)
A, B = allp("partials"), allp("all-partials")
def rows(ps):
    return {(p["id"], v["id"]): (p["title"], v.get("available")) for p in ps for v in p.get("variants") or [] if rx.search(str(v.get("title") or ""))}
ra, rb = rows(A), rows(B)
print("partials: products", len(A), "partial variants", len(ra), "in stock", sum(1 for t, a in ra.values() if a))
print("all-partials: products", len(B), "partial variants", len(rb), "in stock", sum(1 for t, a in rb.values() if a))
only = {k: v for k, v in rb.items() if k not in ra}
print("in all-partials only:", len(only), "in stock", sum(1 for t, a in only.values() if a))
for k, (t, a) in list(only.items())[:15]:
    print("  ", t, "available" if a else "sold out")
print("in partials only:", len([k for k in ra if k not in rb]))
