import json, urllib.request, time
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36", "Accept": "application/json,text/html,*/*"}
def get(u):
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=25)
        return r.status, r.read()
    except Exception as e:
        return getattr(e, "code", type(e).__name__), getattr(e, "read", lambda: b"")() if hasattr(e, "read") else b""
S = "https://www.sovereignscents.in"
for q in ["partials=only&limit=1000&page=1", "limit=50&page=1", "collection=partials&limit=200", "category=partials&limit=200"]:
    c, b = get(f"{S}/api/products?{q}")
    print("API", q, c, len(b))
    try:
        d = json.loads(b); ps = d.get("products") if isinstance(d, dict) else d
        print("  keys", list(d.keys())[:12] if isinstance(d, dict) else type(d).__name__, "n", len(ps) if isinstance(ps, list) else None, "pag", d.get("pagination") if isinstance(d, dict) else None)
        if isinstance(ps, list):
            for p in ps[:6]:
                print("   ", {k: p.get(k) for k in ("name", "brand", "inStock", "category", "collection", "type", "isPartial", "tags")})
            if ps: print("   allkeys", sorted(ps[0].keys()))
    except Exception as e:
        print("  notjson", b[:200])
c, b = get(f"{S}/shop?collection=partials"); print("PAGE", c, len(b), b.count(b"artial"))
c, b = get(f"{S}/"); print("HOME", c, len(b))
import re; print(sorted(set(re.findall(rb'/api/[a-zA-Z0-9_/?=&-]+', b)))[:30])
