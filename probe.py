import os, time, json
os.environ.update(PERFUME_STATE_BRANCH="")
import perfume_new as P
print(time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()))
w = next(x for x in P.WATCHES if x["id"] == "sovereign-partials")
got, why = P.fetch(w)
print("bot read:", why or f"{len(got)} items")
S = P.SOVEREIGN
for q in ("partials=only&limit=1000&page=1", "limit=5&page=1", "collection=partials&limit=50", "category=partials&limit=50", "search=partial&limit=50"):
    d, why = P.read_json(f"{S}/api/products?{q}")
    if d is None:
        print(q, "->", why); continue
    ps = d.get("products") if isinstance(d, dict) else None
    print(q, "-> keys", list(d)[:8] if isinstance(d, dict) else type(d).__name__, "| products", len(ps) if isinstance(ps, list) else ps, "| pagination", d.get("pagination") if isinstance(d, dict) else "")
    if isinstance(ps, list) and ps:
        p = ps[0]
        print("   sample keys:", sorted(p)[:40])
        print("   sample:", {k: p.get(k) for k in ("name", "brand", "category", "collection", "collections", "type", "isPartial", "partial", "tags", "inStock")})
import urllib.request
for path in ("/shop?collection=partials", "/api/collections", "/api/categories"):
    try:
        r = urllib.request.urlopen(urllib.request.Request(S + path, headers={"User-Agent": P.UA if hasattr(P, "UA") else "Mozilla/5.0"}), timeout=20)
        b = r.read().decode("utf-8", "replace")
        print(path, r.status, len(b), b[:400].replace("\n", " "))
    except Exception as e:
        print(path, "->", e)
