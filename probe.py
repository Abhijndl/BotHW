import json, urllib.request
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36", "Accept": "application/json"}
S = "https://www.sovereignscents.in"
def j(q):
    try:
        return json.loads(urllib.request.urlopen(urllib.request.Request(f"{S}/api/products?{q}", headers=UA), timeout=40).read())
    except Exception as e:
        return {"err": repr(e)[:100]}
for q in ["isPartial=true&limit=50", "partials=true&limit=50", "partial=only&limit=50", "partials=only&limit=50", "partials=include&limit=50", "type=Partial&limit=50", "includePartials=true&limit=50"]:
    d = j(q); print(q, d.get("err") or (d.get("pagination") or {}).get("totalCount"), sum(1 for p in d.get("products") or [] if p.get("isPartial")))
allp = []
for page in range(1, 4):
    d = j(f"limit=1000&page={page}")
    ps = d.get("products") or []
    allp += ps
    if not (d.get("pagination") or {}).get("hasMore"): break
print("total", len(allp), "isPartial", sum(1 for p in allp if p.get("isPartial")), "cloneOf", sum(1 for p in allp if p.get("cloneOf")),
      "namePartial", sum(1 for p in allp if "partial" in str(p.get("name")).lower()), "disabled", sum(1 for p in allp if p.get("manuallyDisabled")))
part = [p for p in allp if p.get("isPartial") or p.get("cloneOf") or "partial" in str(p.get("name")).lower()]
for p in sorted(part, key=lambda p: p.get("updatedAt") or "", reverse=True)[:15]:
    print("  ", p.get("brand"), "|", p.get("name"), p.get("isPartial"), bool(p.get("cloneOf")), p.get("inStock"), p.get("manuallyDisabled"), p.get("totalMl"), p.get("updatedAt"), [s.get("size") for s in p.get("sizes") or []][:3])
