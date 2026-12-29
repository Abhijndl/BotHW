#!/usr/bin/env python3
"""FlexyPe on Whiff's Shopify theme: which fields a Buy Now session needs. No order is placed."""
import http.cookiejar, json, re, time, urllib.request, urllib.error
S, SHOP, API = "https://www.whiffculture.com", "0dzeak-1m.myshopify.com", "https://api.flexype.in"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
mask = lambda s: re.sub(r"[A-Za-z0-9_-]{20,}", "…", s)
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))


def req(u, data=None, hd=None):
    h = {"User-Agent": UA, "Accept": "application/json", **(hd or {})}
    if data is not None:
        h["Content-Type"] = "application/json"
        data = json.dumps(data).encode()
    t = time.time()
    try:
        with op.open(urllib.request.Request(u, data=data, headers=h), timeout=20) as r:
            c, b = r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        c, b = e.code, e.read().decode("utf-8", "replace")
    except Exception as e:
        return type(e).__name__, {}, 0
    try:
        return c, json.loads(b), time.time() - t
    except ValueError:
        return c, {"raw": b[:200]}, time.time() - t


js = op.open(urllib.request.Request("https://static.flexype.in/scripts/flexype-v2.min.js", headers={"User-Agent": UA}), timeout=20).read().decode()
for label, pat, a, z in (("metadata fn", r"fn=\(\)=>|fn=function|function fn\(", 50, 900), ("fb", r"[,;]er=\(?", 0, 350),
                         ("sc", r"[,;]_n=\(?", 0, 350), ("ga", r"[,;]or=\(?", 0, 350), ("client", r"onAttemptError:Fn", 900, 100),
                         ("x-headers", r"\"x-[a-z-]+\"", 150, 150)):
    for m in list(re.finditer(pat, js))[:2]:
        print(f"--- {label}: " + js[max(0, m.start() - a):m.end() + z].replace("\n", " "))

c, d, _ = req(f"https://{SHOP}/collections/partial-sale/products.json?limit=250")
p = next(p for p in d["products"] if len(p["variants"]) == 1 and p["variants"][0]["available"])
v = p["variants"][0]
c, d, t = req(f"{S}/cart/add.js", {"items": [{"id": v["id"], "quantity": 1}]})
print("add.js", c, f"{t:.1f}s")
c, cart, t = req(f"{S}/cart.js")
print("cart.js", c, f"{t:.1f}s", "keys", sorted(cart), "items", len(cart.get("items") or []))
base = {"shop_domain": SHOP, "redirect_url": f"{S}/products/{p['handle']}", "items": cart.get("items") or [],
        "attributes": cart.get("attributes") or {}, "note": cart.get("note") or "", "country_code": "IN", "token": cart.get("token")}
blank = {k: "" for k in ("fp_id", "shopify_s", "shopify_y", "flexy_trace_s", "flexy_trace_y", "flexy_trace_p")}
meta = {"analytics": {"fb": {}, "sc": {}, "ga": {}},
        "metadata": {"utm": {}, "orig_referer": "", "referer_host": "", "landing_page": "/"}}
org = {"Origin": S, "Referer": S + "/"}
for name, body, hd in (("+token", base, None), ("+token, site origin", base, org), ("+blank ids", {**base, **blank}, org),
                       ("+metadata", {**base, **blank, **meta}, org), ("wrapped", {"data": {**base, **blank, **meta}}, org)):
    c, d, t = req(f"{API}/v1/public/session", body, hd)
    print("POST", name, c, f"{t:.1f}s", mask(json.dumps(d))[:500])
    sid = ((d.get("data") or {}) if isinstance(d.get("data"), dict) else {}).get("session_id")
    if sid:
        c, d, t = req(f"{API}/v1/public/session/{sid}?source=CHECKOUT")
        s = d.get("data") or {}
        print("GET", c, f"{t:.1f}s keys", sorted(s)[:40], "payable", (s.get("pricing") or {}).get("total_payable"), "price", v["price"],
              "same bottle", [str(x.get("variant_id")) == str(v["id"]) for x in s.get("items") or []],
              "out", [x.get("out_of_stock") for x in s.get("items") or []])
        break
    time.sleep(1.5)
