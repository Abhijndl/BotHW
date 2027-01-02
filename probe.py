import os, time, re, urllib.request
os.environ.update(PERFUME_STATE_BRANCH="")
import perfume_new as P
print(time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()))
S = P.SOVEREIGN
allp = []
for page in (1, 2, 3):
    d, why = P.read_json(f"{S}/api/products?limit=1000&page={page}")
    if d is None:
        print("page", page, why); break
    allp += d.get("products") or []
    if not (d.get("pagination") or {}).get("hasMore"):
        break
part = [p for p in allp if p.get("isPartial")]
print("all products", len(allp), "| isPartial", len(part), "| isPartial in stock", sum(1 for p in part if p.get("inStock") and not p.get("manuallyDisabled")))
for p in sorted(part, key=lambda p: p.get("updatedAt") or "", reverse=True)[:8]:
    print("  ", p.get("brand"), "|", p.get("name"), "| inStock", p.get("inStock"), "| disabled", p.get("manuallyDisabled"), "| updated", p.get("updatedAt"), "| created", p.get("createdAt"))
for q in ("isPartial=true", "partials=true", "partial=true", "partials=1", "type=partial", "partials=only&includeOutOfStock=true"):
    d, why = P.read_json(f"{S}/api/products?{q}&limit=1000&page=1")
    print(q, "->", why or (d.get("pagination") or {}).get("totalCount"))
h = urllib.request.urlopen(urllib.request.Request(S + "/shop?collection=partials", headers={"User-Agent": "Mozilla/5.0"}), timeout=20).read().decode("utf-8", "replace")
js = sorted(set(re.findall(r'/_next/static/chunks/[^"\']+\.js', h)))
print("chunks", len(js))
for c in js:
    try:
        b = urllib.request.urlopen(urllib.request.Request(S + c, headers={"User-Agent": "Mozilla/5.0"}), timeout=20).read().decode("utf-8", "replace")
    except Exception as e:
        continue
    for m in re.finditer(r'.{0,160}(?:partials|isPartial).{0,160}', b):
        print(c.split("/")[-1], "::", m.group(0).replace("\n", " "))
