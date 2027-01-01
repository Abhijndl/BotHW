import gzip, html, re, time, urllib.request, urllib.error
# why Whiff answers 403: one look at each page while the bot is being refused (12 requests in all)
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36")
WWW, SHOP = "https://www.whiffculture.com", "https://0dzeak-1m.myshopify.com"


def get(url, accept):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": accept, "Accept-Encoding": "gzip"})
    t = time.time()
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            code, body, h = r.status, r.read(), r.headers.items()
    except urllib.error.HTTPError as e:
        code, body, h = e.code, e.read(), e.headers.items()
    except Exception as e:
        return 0, type(e).__name__, [], time.time() - t
    h = list(h)
    if any(k.lower() == "content-encoding" and "gzip" in v for k, v in h):
        body = gzip.decompress(body)
    return code, body.decode("utf-8", "replace"), h, time.time() - t


def text(body):
    title = re.search(r"<title[^>]*>(.*?)</title>", body, re.S | re.I)
    b = re.sub(r"<(script|style)\b.*?</\1>", " ", body, flags=re.S | re.I)
    b = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", b))).strip()
    return (title.group(1).strip() if title else ""), b


def show(tag, url, accept="application/json", full=0):
    code, body, h, dt = get(url, accept)
    title, t = text(body)
    print(f"\n== {tag}: {code} in {dt:.2f}s, {len(body)} bytes, title={title!r}")
    if code != 200:
        for k, v in h:
            print("   ", k, "=", "(hidden)" if k.lower() in ("set-cookie", "report-to", "nel") else v[:300])
        print("    text:", t[:900])
    else:
        keep = {k: v[:80] for k, v in h if k.lower() in ("server", "powered-by", "cf-cache-status", "x-cache", "retry-after")}
        print("   ", keep, "|", (body if full else t)[:full or 160].replace("\n", "\n    "))


print(time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()))
show("whiff list, myshopify", f"{SHOP}/collections/partial-sale/products.json?limit=250")
show("whiff list, www", f"{WWW}/collections/partial-sale/products.json?limit=250")
show("whiff home page", f"{WWW}/", "text/html")
show("whiff partials page", f"{WWW}/collections/partial-sale", "text/html")
show("whiff cart.js", f"{WWW}/cart.js")
show("whiff robots.txt", f"{WWW}/robots.txt", "text/plain", 3500)
show("whiff terms", f"{WWW}/policies/terms-of-service", "text/html")
# the same read on other Shopify shops, same runner, same minute
for s in ("https://www.scentoria.co.in", "https://www.scentira.in", "https://www.sillageperfumes.in",
          "https://www.fragranceheaven.in"):
    show(s, f"{s}/products.json?limit=1")
show("whiff list, myshopify, again", f"{SHOP}/collections/partial-sale/products.json?limit=250")
print(time.strftime("\n%Y-%m-%d %H:%M:%S UTC", time.gmtime()))
