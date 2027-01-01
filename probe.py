import html, os, re, time, urllib.request, urllib.error
# the fixed perfume.py (perfume_new.py) against the real shop: reads only, no Telegram, no memory
os.environ["PERFUME_STATE_BRANCH"] = ""
import perfume_new as P
WWW = "https://www.whiffculture.com"
print(time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()))


def bare():
    req = urllib.request.Request(f"{P.WHIFF_SHOP}/collections/partial-sale/products.json?limit=1",
                                 headers={"User-Agent": P.UA, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return f"{r.status}: bot check relaxed for this runner"
    except urllib.error.HTTPError as e:
        return f"{e.code} {e.headers.get('cf-mitigated')}: strict spell"


print("read without a language:", bare())
for path, accept in (("/robots.txt", "text/plain"), ("/policies/terms-of-service", "text/html")):
    time.sleep(2)
    code, body = P.get(WWW + path, accept=accept)
    t = body
    if "html" in accept:
        t = re.sub(r"<(script|style)\b.*?</\1>", " ", t, flags=re.S | re.I)
        t = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t)))
        print(f"\n{path}: {code}, {len(t)} chars; sentences naming bots or automation:")
        for s in re.split(r"(?<=[.;:])\s", t):
            if re.search(r"\b(bots?|robots?|spider|crawl|scrap|automat|data mining|harvest|resell|resale)", s, re.I):
                print("   -", s.strip()[:500])
    else:
        print(f"\n{path}: {code}\n{t[:3800]}")
print()
for wid in ("whiff-partials", "whiff-flash", "whiff-testers"):
    w = next(x for x in P.WATCHES if x["id"] == wid)
    for tag, live in (("shop", w["live"]), ("www ", WWW + "/collections/" + w["live"].split("/collections/", 1)[1])):
        time.sleep(1)
        got, why = P.fetch_live({**w, "live": live})
        print(f"{wid:15} {tag}", why or f"{len(got)} products, {sum(P.available(p['variants']) for p in got)} in stock")
print("read without a language:", bare())
print(time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()))
