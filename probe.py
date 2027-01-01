import gzip, json, time, urllib.request, urllib.error
# is the bot check about one header? same runner, same minute, with and without Accept-Language
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36")
LANG = {"Accept-Language": "en-IN,en;q=0.9"}
WHIFF = "collections/partial-sale/products.json?limit=250"
LISTS = [("whiff myshopify", "https://0dzeak-1m.myshopify.com/" + WHIFF), ("whiff www", "https://www.whiffculture.com/" + WHIFF),
         ("scentoria", "https://www.scentoria.co.in/collections/partials/products.json?limit=250"),
         ("scentira", "https://www.scentira.in/collections/new-offers/products.json?limit=250"),
         ("sillage", "https://www.sillageperfumes.in/collections/sale/products.json?limit=250"),
         ("fheaven", "https://www.fragranceheaven.in/collections/miniatures/products.json?limit=250")]
WAYS = [("no language", {}, ""), ("en-IN", LANG, ""), ("en-IN + country=IN", LANG, "&country=IN")]


def read(url, hd):
    req = urllib.request.Request(f"{url}&_={int(time.time() * 1000)}",
                                 headers={"User-Agent": UA, "Accept": "application/json", "Accept-Encoding": "gzip", **hd})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            body = r.read()
            if "gzip" in (r.headers.get("Content-Encoding") or ""):
                body = gzip.decompress(body)
            ps = json.loads(body)["products"]
            return f"200, {len(ps)} products, {sum(any(v.get('available') for v in p['variants']) for p in ps)} in stock"
    except urllib.error.HTTPError as e:
        return f"{e.code}, cf-mitigated={e.headers.get('cf-mitigated')}"
    except Exception as e:
        return type(e).__name__


print(time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()))
for rnd, ways in ((1, WAYS), (2, WAYS[::-1])):
    for shop, url in LISTS:
        for way, hd, extra in ways:
            if extra and not shop.startswith("whiff"):
                continue
            print(f"round {rnd} | {shop:16} | {way:19} | {read(url + extra, hd)}", flush=True)
            time.sleep(1)
print(time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()))
