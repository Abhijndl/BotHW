#!/usr/bin/env python3
"""Whiff alert cart links: myshopify vs the site, after the 27 Dec move to a Shopify theme."""
import json, re, urllib.request, urllib.error
S, SHOP = "https://www.whiffculture.com", "https://0dzeak-1m.myshopify.com"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


op = urllib.request.build_opener(NoRedirect)


def hop(u):
    try:
        r = op.open(urllib.request.Request(u, headers={"User-Agent": UA, "Accept": "text/html", "Accept-Language": "en-IN,en;q=0.9"}), timeout=20)
        return r.status, r.headers.get("Location"), r.read(3000).decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("Location"), e.read(3000).decode("utf-8", "replace")
    except Exception as e:
        return type(e).__name__, None, ""


req = urllib.request.Request(f"{SHOP}/collections/partial-sale/products.json?limit=250", headers={"User-Agent": UA})
ps = json.loads(urllib.request.urlopen(req, timeout=20).read())["products"]
p = next(p for p in ps if len(p["variants"]) == 1 and p["variants"][0]["available"])
vid = p["variants"][0]["id"]
for base in (SHOP, S):
    u = f"{base}/cart/{vid}:1"
    for n in range(4):
        c, loc, body = hop(u)
        t = re.search(r"<title>(.*?)</title>", body, re.S)
        print(base[-22:], "hop", n, c, re.sub(r"/[A-Za-z0-9_-]{20,}", "/…", (loc or "")[:120]),
              (t.group(1).strip()[:80] if t else ""), "| sold out" if re.search(r"sold out|unavailable", body, re.I) else "")
        if not loc:
            break
        u = loc if loc.startswith("http") else re.match(r"https?://[^/]+", u).group(0) + loc
