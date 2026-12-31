import gzip, json, time, urllib.request, urllib.error
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"


def get(url, hd):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "gzip", **hd})
    t = time.time()
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            code, body, h = r.status, r.read(), dict(r.headers.items())
    except urllib.error.HTTPError as e:
        code, body, h = e.code, e.read(), dict(e.headers.items())
    if "gzip" in h.get("Content-Encoding", ""):
        body = gzip.decompress(body)
    return code, body.decode("utf-8", "replace"), h, time.time() - t


def show(tag, url, hd):
    code, body, h, dt = get(url, hd)
    keep = {k: v for k, v in h.items() if k.lower() in ("content-type", "age", "cache-control", "cf-cache-status", "x-cache", "location", "server")}
    try:
        ps = json.loads(body)["products"]
        info = f"products {len(ps)} available {sum(1 for p in ps if any(v.get('available') for v in p['variants']))}"
    except Exception:
        info = f"not json; initialProducts={'initialProducts' in body}; head={body[:150]!r}"
    print(f"{tag}: {code} {dt:.2f}s {info} {keep}")


J = {"Accept": "application/json"}
for i in range(3):
    show("shop partial-sale", f"https://0dzeak-1m.myshopify.com/collections/partial-sale/products.json?limit=250&_={int(time.time()*1000)}", J)
    show("www  partial-sale", f"https://www.whiffculture.com/collections/partial-sale/products.json?limit=250&_={int(time.time()*1000)}", J)
    time.sleep(3)
show("www page partial-bottles RSC", "https://www.whiffculture.com/collections/partial-bottles", {"Accept": "text/x-component", "RSC": "1"})
show("www page partial-sale RSC", "https://www.whiffculture.com/collections/partial-sale", {"Accept": "text/x-component", "RSC": "1"})
