#!/usr/bin/env python3
"""Probe #110: the Favourites (shortlist) and recently-viewed APIs - how the site calls them, then call them
for the Dodge (open), Ferrari and Porsche 908 (not open) as a guest with pincode 248001."""
import json, re, time
from curl_cffi import requests as cr

S = cr.Session(impersonate="chrome124")
S.headers.update({"Accept-Language": "en-IN,en;q=0.9"})
CARS = {"25052396": "Dodge", "25052440": "Ferrari", "25045673": "Porsche908"}


def log(*a):
    print(f"[{time.strftime('%H:%M:%S', time.gmtime(time.time() + 19800))} IST]", *a, flush=True)


S.get("https://www.firstcry.com/", timeout=30)
js = {}
for u in ("https://cdn.fcglcdn.com/brainbees/php/js/myshortlist.min.1.6.js",
          "https://cdn.fcglcdn.com/brainbees/js/v8/cart-deployment-v2.16.min.js",
          "https://cdn.fcglcdn.com/brainbees/js/footerstrip3.0.min.js"):
    try:
        r = S.get(u, timeout=30)
        js[u] = r.text if r.status_code == 200 else ""
        log("[JS]", u.rsplit("/", 1)[-1], r.status_code, len(r.text))
    except Exception as e:
        log("[JS] failed", u, e)
# the script urls may differ: take them from the shortlist page
pg = S.get("https://www.firstcry.com/myshortlist", timeout=30).text
for u in re.findall(r'<script[^>]+src="([^"]+)"', pg):
    u = u if u.startswith("http") else "https:" + u
    if any(k in u for k in ("myshortlist", "cart-deployment", "footerstrip", "master-common")) and u not in js:
        r = S.get(u, timeout=30)
        js[u] = r.text
        log("[JS]", u, r.status_code, len(r.text))
for m in re.findall(r"(?:node_url|nodeurl|NodeUrl|NODE_URL)\s*[=:]\s*[^;,]{0,120}", pg)[:6]:
    log("[page node_url]", m)
for u, t in js.items():
    name = u.rsplit("/", 1)[-1][:40]
    for m in re.findall(r"(?:node_url|nodeurl|NodeUrl|NODE_URL)\s*[=:]\s*[^;,]{0,120}", t)[:4]:
        log(f"[{name} node_url]", m)
    for pat in (r".{0,300}api/shortlist[^d].{0,700}", r".{0,200}function CartAjaxCall.{0,500}",
                r".{0,400}ShowMyRecentShortList.{0,400}", r".{0,300}ShowMyRecentViewList.{0,500}"):
        for m in re.findall(pat, t)[:2]:
            log(f"[{name}]", m.replace("\n", " ")[:1200])

# try the endpoints as a guest
ids = list(CARS)
bases = ["https://www.firstcry.com/", "https://www.firstcry.com/node/", "https://napi.firstcry.com/",
         "https://www.firstcry.com/m/"]
for b in re.findall(r"https?://[a-z0-9.-]+(?:/[a-z0-9_-]+)*/", " ".join(js.values()) + pg):
    if ("node" in b or "api" in b) and "firstcry" in b and b not in bases and len(bases) < 12:
        bases.append(b)
log("[bases]", bases)
H = {"Content-Type": "application/json; charset=utf-8", "Accept": "application/json, text/javascript, */*; q=0.01",
     "X-Requested-With": "XMLHttpRequest", "Origin": "https://www.firstcry.com", "Referer": "https://www.firstcry.com/myshortlist"}
bodies = [lambda s: {"productID": s}, lambda s: {"productID": s, "ftk": "", "pcode": "248001"},
          lambda s: {"ftk": "", "shortlist": s, "pcode": "248001"}, lambda s: {"pids": s, "pcode": "248001"}]
for path in ("api/shortlist", "api/product/info/ShowMyRecentShortList", "api/ShowMyRecentShortList",
             "api/product/info/ShowMyRecentViewList", "api/ShowMyRecentViewList"):
    for b in bases[:6]:
        for sep in (",", "|"):
            for mk in bodies[:2] if "Recent" in path else bodies:
                body = mk(sep.join(ids))
                try:
                    r = S.post(b + path, data=json.dumps(body), headers=H, timeout=20)
                except Exception as e:
                    continue
                t = r.text or ""
                if r.status_code == 200 and len(t) > 30 and not t.lstrip().startswith("<"):
                    log(f"[HIT] {b}{path} sep={sep!r} body={list(body)} -> {len(t)} bytes")
                    log("      ", t[:1500].replace("\n", " "))
                    for pid, nm in CARS.items():
                        k = t.find(pid)
                        if k >= 0:
                            log(f"      [{nm}]", t[max(0, k - 200):k + 700].replace("\n", " "))
                    break
log("done")
