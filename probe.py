#!/usr/bin/env python3
"""Probe #109: what does the Favourites (shortlist) / recently-viewed list read its stock from?
Live comparison: the Dodge (25052396) is open in the app, the Ferrari (25052440) and Porsche 908 (25045673) not yet.
Also: parse CurrentProductDetailJSON properly (is the page's CS flickering?)."""
import json, re, time
from curl_cffi import requests as cr

T0 = time.time()
CARS = {"25052396": "Dodge", "25052440": "Ferrari", "25045673": "Porsche908"}
S = cr.Session(impersonate="chrome124")
S.headers.update({"Accept-Language": "en-IN,en;q=0.9"})


def log(*a):
    print(f"[{time.strftime('%H:%M:%S', time.gmtime(time.time() + 19800))} IST]", *a, flush=True)


def json_after(txt, pat):
    m = re.search(pat, txt)
    if not m:
        return None
    i = txt.find("{", m.end() - 1)
    depth, ins, esc = 0, False, False
    for j in range(i, min(len(txt), i + 3_000_000)):
        c = txt[j]
        if ins:
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == '"':
                ins = False
        elif c == '"':
            ins = True
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                try:
                    return json.loads(txt[i:j + 1])
                except Exception:
                    return None
    return None


# 1) the page's own JSON, three reads each
for rnd in range(3):
    for pid, nm in CARS.items():
        try:
            r = S.get(f"https://www.firstcry.com/hot-wheels/x/{pid}/product-detail?fresh={int(time.time() * 1000) % 10**9}",
                      timeout=30, headers={"Cache-Control": "no-cache"})
            cur = json_after(r.text, r"CurrentProductDetailJSON\s*=\s*\{") or {}
            e = cur.get(pid) or {}
            keys = {k: e.get(k) for k in list(e)[:0]}
            log(f"[{nm} page #{rnd}] http {r.status_code} CS={e.get('CS')!r} keys={len(e)} "
                f"other={ {k: v for k, v in e.items() if re.search('(?i)stock|stk|oos|notify|avail|qty|sell', k)} }")
            if rnd == 0 and nm == "Dodge":
                log("   dodge keys:", sorted(e.keys())[:80])
        except Exception as ex:
            log(f"[{nm} page #{rnd}] failed {ex}")
    time.sleep(5)

# 2) the shortlist page and the scripts it loads
seen_js = set()
for url in ("https://www.firstcry.com/myshortlist", "https://www.firstcry.com/myaccount",
            "https://www.firstcry.com/hot-wheels/x/25052396/product-detail"):
    try:
        r = S.get(url, timeout=30, allow_redirects=True)
        t = r.text
        log(f"[PAGE] {url} -> {r.status_code} {str(r.url)[:100]} len={len(t)}")
        js = [u if u.startswith("http") else "https:" + u for u in re.findall(r'<script[^>]+src="([^"]+)"', t)]
        js = [u for u in js if "fcglcdn" in u or "firstcry" in u]
        log("   scripts:", [u.rsplit("/", 1)[-1][:60] for u in js][:30])
        for pat in (r"(?i)[^\"'\s]{0,80}shortlist[^\"'\s]{0,80}", r"(?i)[^\"'\s]{0,80}recentl?y?view[^\"'\s]{0,80}",
                    r"[^\"'\s]{0,40}jarvis[^\"'\s]{0,80}"):
            for mm in sorted(set(re.findall(pat, t)))[:10]:
                log("   inline:", mm[:220])
        for u in js:
            if u in seen_js:
                continue
            seen_js.add(u)
            try:
                b = S.get(u, timeout=30).text
            except Exception:
                continue
            hits = []
            for pat in (r"(?i).{0,140}(?:GetShortlist|shortlistproduct|ShortList\w*\.svc|/shortlist\w*|wishlist\w*\.svc).{0,160}",
                        r"(?i).{0,140}(?:recentlyviewed|RecentView\w*|recentlyview\w*).{0,160}",
                        r".{0,100}jarvis\.fcappservices.{0,160}"):
                hits += re.findall(pat, b)[:4]
            if hits:
                log(f"   [JS {u.rsplit('/', 1)[-1][:50]}] {len(b)} bytes")
                for h in hits[:10]:
                    log("      ", h.replace("\n", " ")[:300])
    except Exception as ex:
        log(f"[PAGE] {url} failed {ex}")
log("done")
