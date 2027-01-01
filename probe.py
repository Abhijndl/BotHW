import collections, gzip, json, time, urllib.request, urllib.error
# would the public shop API hold for a long block: 10 minutes at the bot's own pace (one read every 2 s), nothing else
SHOP = "https://0dzeak-1m.myshopify.com"
API = SHOP + "/api/2026-10/graphql.json"
ME = "perfume-restock-watcher/1.0 (personal stock alerts)"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36")
Q = json.dumps({"query": 'query @inContext(country: IN) { a: collection(handle: "partial-sale") { products(first: 250) { nodes { '
                         "handle availableForSale variants(first: 5) { nodes { id title availableForSale price { amount } "
                         "compareAtPrice { amount } } } } } } }"}).encode()


def old_way():
    req = urllib.request.Request(f"{SHOP}/collections/partial-sale/products.json?limit=1&_={int(time.time() * 1000)}",
                                 headers={"User-Agent": UA, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return str(r.status)
    except urllib.error.HTTPError as e:
        return str(e.code)
    except Exception as e:
        return type(e).__name__


def api():
    req = urllib.request.Request(API, data=Q, headers={"User-Agent": ME, "Accept": "application/json",
                                                       "Content-Type": "application/json", "Accept-Encoding": "gzip"})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            raw = r.read()
            d = json.loads(gzip.decompress(raw) if "gzip" in (r.headers.get("Content-Encoding") or "") else raw)
            if d.get("errors"):
                return "error " + str(d["errors"])[:120], None
            return "200", frozenset(n["handle"] for n in d["data"]["a"]["products"]["nodes"] if n["availableForSale"])
    except urllib.error.HTTPError as e:
        return f"{e.code} {e.headers.get('cf-mitigated') or ''} retry-after={e.headers.get('Retry-After')}".strip(), None
    except Exception as e:
        return type(e).__name__, None


t0, seen, took, old, last = time.time(), collections.Counter(), [], [], None
print(time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()), flush=True)
next_old = 0
while time.time() - t0 < 600:
    if time.time() >= next_old:
        old.append(old_way())
        next_old = time.time() + 60
    t = time.time()
    code, inn = api()
    took.append(time.time() - t)
    if code not in seen:
        print(f"{time.time() - t0:5.0f} s, read {sum(seen.values()) + 1}: first {code}", flush=True)
    seen[code] += 1
    if inn is not None:
        if last is not None and inn != last:
            print(f"{time.strftime('%H:%M:%S')} stock changed: in {sorted(inn - last)} out {sorted(last - inn)}", flush=True)
        last = inn
    time.sleep(max(0, 2 - (time.time() - t)))
took.sort()
print("API answers:", dict(seen), f"| median {took[len(took) // 2]:.2f} s, slowest {took[-1]:.2f} s")
print("old way, once a minute:", old)
print(time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()))
