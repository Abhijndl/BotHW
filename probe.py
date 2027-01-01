import os, time, urllib.request, urllib.error
# the reader now on main against the real shop, next to the old way of asking; reads only
os.environ["PERFUME_STATE_BRANCH"] = ""
import perfume_new as P


def old_way():
    req = urllib.request.Request(f"{P.WHIFF_SHOP}/collections/partial-sale/products.json?limit=250&_={int(time.time() * 1000)}",
                                 headers={"User-Agent": P.UA, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return f"{r.status} let through"
    except urllib.error.HTTPError as e:
        return f"{e.code} refused ({e.headers.get('cf-mitigated')})"


print(time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()))
for _ in range(3):
    print("old way:", old_way())
    for wid in ("whiff-partials", "whiff-flash", "whiff-testers"):
        w = next(x for x in P.WATCHES if x["id"] == wid)
        got, why = P.fetch(w)
        print(f"   fixed reader {wid:15}", why or f"{len(got)} products, {sum(P.available(p['variants']) for p in got)} in stock"
              + (" (site's own list)" if got and got[0].get("_page") else ""))
        time.sleep(1)
    time.sleep(3)
print(time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()))
