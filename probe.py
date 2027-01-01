import gzip, json, os, time, urllib.request, urllib.error
# can Shopify's public shop API (no token) tell Whiff's stock as well as the list the bot reads; reads only
os.environ["PERFUME_STATE_BRANCH"] = ""
import perfume_new as P
API = P.WHIFF_SHOP + "/api/2026-10/graphql.json"
ME = "perfume-restock-watcher/1.0 (personal stock alerts)"      # says plainly it's a bot
LISTS = {"whiff-partials": "partial-sale", "whiff-flash": "flash-sale", "whiff-testers": "testers"}


def old_way():
    req = urllib.request.Request(f"{P.WHIFF_SHOP}/collections/partial-sale/products.json?limit=250&_={int(time.time() * 1000)}",
                                 headers={"User-Agent": P.UA, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return f"{r.status} let through (relaxed now)"
    except urllib.error.HTTPError as e:
        return f"{e.code} refused ({e.headers.get('cf-mitigated')}): strict spell"


def ask(query):
    req = urllib.request.Request(API, data=json.dumps({"query": query}).encode(), headers={
        "User-Agent": ME, "Accept": "application/json", "Content-Type": "application/json", "Accept-Encoding": "gzip"})
    t = time.time()
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            raw, code, h = r.read(), r.status, r.headers
            size = len(raw)
            if "gzip" in (h.get("Content-Encoding") or ""):
                raw = gzip.decompress(raw)
            return code, json.loads(raw), size, time.time() - t, h.get("X-Shopify-API-Version")
    except urllib.error.HTTPError as e:
        return e.code, {"refused": e.headers.get("cf-mitigated"), "text": e.read()[:200].decode("utf-8", "replace") if not e.headers.get("Content-Encoding") else ""}, 0, time.time() - t, ""


def q(body):
    return "query @inContext(country: IN) { " + body + " }"


def part(alias, handle, variants, first=250):
    v = f" variants(first: {variants}) {{ nodes {{ id title availableForSale price {{ amount }} }} }}" if variants else ""
    return (f'{alias}: collection(handle: "{handle}") {{ products(first: {first}) {{ pageInfo {{ hasNextPage }} '
            f"nodes {{ id handle title availableForSale{v} }} }} }}")


print(time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()))
print("old way:", old_way())
for tag, body in (("partials, stock only", part("a", "partial-sale", 0)), ("partials, one size each with price", part("a", "partial-sale", 1)),
                  ("partials, up to 3 sizes", part("a", "partial-sale", 3)),
                  ("all three lists, stock only", " ".join(part(a, h, 0) for a, h in zip("abc", LISTS.values())))):
    code, d, size, dt, ver = ask(q(body))
    err = [e.get("message", "")[:160] for e in d.get("errors") or []] if isinstance(d, dict) else d
    cost = ((d.get("extensions") or {}).get("cost") or {}) if isinstance(d, dict) else {}
    n = {k: (len(v["products"]["nodes"]), sum(x["availableForSale"] for x in v["products"]["nodes"]), v["products"]["pageInfo"]["hasNextPage"])
         for k, v in (d.get("data") or {}).items() if v} if isinstance(d, dict) else {}
    print(f"API | {tag:36} | {code} {n or d.get('refused') or ''} {size} bytes {dt:.2f} s, version {ver}, cost {cost.get('requestedQueryCost')}, errors {err}")
    time.sleep(1)
print("\nsame stock as the list the bot reads?")
for wid, h in LISTS.items():
    w = next(x for x in P.WATCHES if x["id"] == wid)
    got, why = P.fetch(w)
    code, d, size, dt, _ = ask(q(part("a", h, 1)))
    if got is None or code != 200 or not (d.get("data") or {}).get("a"):
        print("  ", wid, "list:", why or "fine", "| API:", code, str(d)[:200])
        continue
    L = {p["handle"]: (P.available(p["variants"]), float(p["variants"][0]["price"])) for p in got}
    A = {p["handle"]: (p["availableForSale"], float(p["variants"]["nodes"][0]["price"]["amount"])) for p in d["data"]["a"]["products"]["nodes"]}
    diff = {k: (L.get(k), A.get(k)) for k in set(L) | set(A) if L.get(k) != A.get(k)}
    print(f"   {wid}: list {len(L)}/{sum(a for a, _ in L.values())} in stock, API {len(A)}/{sum(a for a, _ in A.values())} in stock, differences {len(diff)} {dict(list(diff.items())[:4])}")
    time.sleep(1)
print("\nAPI 10 times, 2 s apart")
seen = []
for _ in range(10):
    code, d, size, dt, _v = ask(q(part("a", "partial-sale", 0)))
    nodes = ((d.get("data") or {}).get("a") or {}).get("products", {}).get("nodes") if code == 200 else None
    seen.append(f"{code}:{sum(x['availableForSale'] for x in nodes) if nodes else '-'} {dt:.2f}s")
    time.sleep(2)
print("  ", seen)
print("old way:", old_way())
print(time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()))
