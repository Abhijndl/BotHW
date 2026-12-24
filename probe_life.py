#!/usr/bin/env python3
"""How long a Whiff Culture FlexyPe checkout link keeps opening. One link, a few reads; its id is never printed."""
import json, subprocess, time, urllib.request, urllib.error

SITE = "https://www.whiffculture.com"
SHOP = "https://0dzeak-1m.myshopify.com"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36")
OUT = []


def call(url, body=None):
    req = urllib.request.Request(url, data=None if body is None else json.dumps(body).encode(),
                                 headers={"User-Agent": UA, "Accept": "application/json",
                                          "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, {}
    except Exception as e:
        return type(e).__name__, {}


def note(line):
    OUT.append(time.strftime("%H:%M:%S ") + line)
    print(OUT[-1], flush=True)
    with open("probe_life_log.txt", "w") as f:
        f.write("\n".join(OUT) + "\n")
    subprocess.run("git add -f probe_life_log.txt && git commit -qm 'link life log [skip ci]' && "
                   "for i in 1 2 3; do git pull -q --rebase origin claude/probe && "
                   "git push -q origin HEAD:claude/probe && break; sleep 4; done", shell=True)


prods = call(f"{SHOP}/collections/partial-sale/products.json?limit=250")[1]["products"]
p, v = next((p, v) for p in prods for v in p["variants"] if v["available"])
item = {"slug": p["handle"], "name": p["title"], "size": v["title"], "price": float(v["price"]), "quantity": 1,
        "shopifyVariantId": f"gid://shopify/ProductVariant/{v['id']}"}
code, d = call(f"{SITE}/api/checkout", {"items": [item], "returnUrl": f"{SITE}/cart"})
t0, sid = time.time(), d.get("sessionId")
note(f"made: {code} {d.get('provider')} {p['title']} Rs {v['price']}")
for m in (1, 5, 10, 20, 30, 45, 60, 90, 120, 180, 240, 300) if sid else ():
    time.sleep(max(0, t0 + m * 60 - time.time()))
    code, s = call(f"https://api.flexype.in/v1/public/session/{sid}?source=CHECKOUT")
    data = s.get("data") or {}
    its = data.get("items") or [{}]
    note(f"after {m} min: {code} state {data.get('session_state')} item {its[0].get('title')} "
         f"Rs {(data.get('pricing') or {}).get('total_payable')} sold out {its[0].get('out_of_stock')}")
