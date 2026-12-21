#!/usr/bin/env python3
"""Sovereign Scents partials reader check + Whiff Lalique flash item."""
import json, re, time, urllib.request
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"


def get(u):
    try:
        req = urllib.request.Request(u, headers={"User-Agent": UA, "Accept": "application/json,text/html"})
        with urllib.request.urlopen(req, timeout=25) as r:
            return r.status, r.read()
    except Exception as e:
        return repr(e)[:200], b""


S = "https://www.sovereignscents.in"
for q in ["partials=only&limit=1000&page=1", "limit=5&page=1", "collection=partials&limit=50",
          "category=partials&limit=50", "partials=true&limit=50", "isPartial=true&limit=50"]:
    st, b = get(f"{S}/api/products?{q}")
    print("==", q, st, len(b))
    try:
        d = json.loads(b)
        ps = d.get("products") if isinstance(d, dict) else None
        print(" keys", list(d)[:10] if isinstance(d, dict) else type(d), "n", len(ps) if isinstance(ps, list) else None,
              "pag", d.get("pagination") if isinstance(d, dict) else None)
        if ps:
            p = ps[0]
            print(" first keys", sorted(p)[:40])
            print(" sample", {k: p.get(k) for k in ("name", "brand", "inStock", "isPartial", "partial", "category",
                                                    "collection", "collections", "tags", "type")})
            print(" partial-ish", sum(1 for p in ps if "partial" in json.dumps(p).lower()))
    except Exception:
        print(" not json", b[:200])
st, b = get(f"{S}/shop?collection=partials")
txt = b.decode("utf-8", "replace")
print("== shop page", st, len(b))
print(" api refs", sorted(set(re.findall(r"/api/[A-Za-z0-9_/?=&.-]+", txt)))[:30])
print(" js", sorted(set(re.findall(r"/_next/static/chunks/[A-Za-z0-9_/.-]+\.js", txt)))[:40])
print(" partial mentions", len(re.findall(r"(?i)partial", txt)))
st, b = get(f"https://0dzeak-1m.myshopify.com/products/lalique-encre-noire-edt-flash-sale.json?_={int(time.time() * 1000)}")
try:
    p = json.loads(b)["product"]
    print("lalique", p.get("published_at"), p.get("updated_at"), [(v.get("available"), v.get("updated_at")) for v in p["variants"]])
except Exception:
    print("lalique", st, b[:200])
