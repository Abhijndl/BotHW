import gzip, html, json, re, time, urllib.request, urllib.error
# does the language header plus country=IN give the true stock on all three Whiff lists, and does the cart question need it too
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36")
LANG = {"Accept-Language": "en-IN,en;q=0.9"}
WWW, SHOP = "https://www.whiffculture.com", "https://0dzeak-1m.myshopify.com"
OUT = {"at": int(time.time()), "sets": {}}


def ask(url, hd, accept="application/json", body=None):
    h = {"User-Agent": UA, "Accept": accept, "Accept-Encoding": "gzip", **hd}
    if body is not None:
        h["Content-Type"] = "application/json"
    req = urllib.request.Request(url, headers=h, data=None if body is None else json.dumps(body).encode())
    t = time.time()
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            code, raw, rh = r.status, r.read(), dict(r.headers.items())
    except urllib.error.HTTPError as e:
        code, raw, rh = e.code, e.read(), dict(e.headers.items())
    except Exception as e:
        return 0, type(e).__name__, {}, time.time() - t
    if "gzip" in rh.get("Content-Encoding", ""):
        raw = gzip.decompress(raw)
    return code, raw.decode("utf-8", "replace"), rh, time.time() - t


def stock(base, coll, hd, extra):
    code, body, rh, dt = ask(f"{base}/collections/{coll}/products.json?limit=250&page=1&_={int(time.time() * 1000)}{extra}", hd)
    if code != 200:
        return None, f"{code} {rh.get('Cf-Mitigated') or rh.get('cf-mitigated') or ''}", rh, dt
    ps = json.loads(body)["products"]
    return {p["handle"]: [[v["id"], v["price"], bool(v.get("available"))] for v in p["variants"]] for p in ps}, "", rh, dt


print(time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()))
WAYS = [("shop, no language", SHOP, {}, ""), ("shop, en-IN + IN", SHOP, LANG, "&country=IN"),
        ("www, en-IN", WWW, LANG, ""), ("www, en-IN + IN", WWW, LANG, "&country=IN")]
for coll in ("partial-sale", "flash-sale", "testers"):
    for way, base, hd, extra in WAYS:
        got, why, rh, dt = stock(base, coll, hd, extra)
        OUT["sets"][f"{coll}|{way}"] = got
        n = f"{len(got)} products, {sum(any(x[2] for x in v) for v in got.values())} in stock" if got is not None else why
        print(f"{coll:13} | {way:18} | {n} ({dt:.2f} s)")
        if coll == "partial-sale" and got is not None:
            print("      ", {k: v[:120] for k, v in rh.items() if re.search(r"cache|age|server-timing|vary|powered|content-language", k, re.I)})
        time.sleep(0.7)

print("\nsame read 12 times, 2 s apart (shop, en-IN + IN)")
seen = []
for _ in range(12):
    got, why, rh, dt = stock(SHOP, "partial-sale", LANG, "&country=IN")
    seen.append(why or str(sum(any(x[2] for x in v) for v in got.values())))
    time.sleep(2)
print("   in stock each time:", seen)

good = OUT["sets"].get("partial-sale|www, en-IN") or {}
inn = next((v[0] for h in good.values() for v in h if v[2]), None)
out = next((v[0] for h in good.values() for v in h if not v[2]), None)
print("\ncart question (an anonymous empty cart, one bottle)")
for tag, vid, hd in (("in stock, no language", inn, {}), ("in stock, en-IN", inn, LANG), ("sold out, en-IN", out, LANG)):
    if vid:
        code, body, rh, dt = ask(f"{WWW}/cart/add.js", hd, body={"items": [{"id": vid, "quantity": 1}]})
        try:
            d = json.loads(body)
            said = f"items={len(d.get('items') or [])} {d.get('description') or d.get('message') or ''}"
        except ValueError:
            said = f"not json, cf-mitigated={rh.get('Cf-Mitigated') or rh.get('cf-mitigated')}"
        print(f"   {tag:22} | {code} {said[:160]} ({dt:.2f} s)")
        time.sleep(1)

print("\nrobots.txt")
code, body, rh, dt = ask(f"{WWW}/robots.txt", LANG, "text/plain")
print(code, body[:2600])
print("\nterms")
code, body, rh, dt = ask(f"{WWW}/policies/terms-of-service", LANG, "text/html")
t = re.sub(r"<(script|style)\b.*?</\1>", " ", body, flags=re.S | re.I)
t = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t)))
print(code, len(t), "chars;", "lines naming bots or automation:")
for s in re.split(r"(?<=[.;:])\s", t):
    if re.search(r"\b(bots?|robots?|spider|crawl|scrap|automat|data mining|harvest)", s, re.I):
        print("   -", s.strip()[:400])
json.dump(OUT, open("probe_report.json", "w"), separators=(",", ":"))
print(time.strftime("\n%Y-%m-%d %H:%M:%S UTC", time.gmtime()))
