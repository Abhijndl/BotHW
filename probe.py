#!/usr/bin/env python3
"""Whiff Culture items the bot remembers as in stock that its lists no longer show: gone, moved, or still on sale?"""
import collections, json, subprocess, time, urllib.request, urllib.error

SHOP = "https://0dzeak-1m.myshopify.com"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36")


def call(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=25) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, {}
    except Exception as e:
        return type(e).__name__, {}


subprocess.run("git fetch -q --depth=1 origin perfume-state", shell=True, check=True)
st = json.loads(subprocess.check_output("git show FETCH_HEAD:perfume.json", shell=True))
today = int(time.time() // 86400)
for wid, coll in (("whiff-partials", "partial-sale"), ("whiff-flash", "flash-sale"), ("whiff-testers", "testers")):
    live, page = {}, 1
    while True:
        got = call(f"{SHOP}/collections/{coll}/products.json?limit=250&page={page}&_={int(time.time())}")[1]["products"]
        live.update({p["handle"]: any(v["available"] for v in p["variants"]) for p in got})
        page += 1
        if len(got) < 250:
            break
    items = st["w"][wid]["items"]
    lost = {k: it for k, it in items.items() if it.get("a") and k not in live}
    days = collections.Counter(today - it.get("s", today) for it in lost.values())
    print(f"\n{wid}: {len(lost)} remembered in stock but not listed; days since last listed: {dict(sorted(days.items()))}")
    seen = collections.Counter()
    for k in list(lost)[:25]:
        code, d = call(f"{SHOP}/products/{k}.js")
        what = f"HTTP {code}" if code != 200 else ("on sale elsewhere" if d.get("available") else "page exists, sold out")
        seen[what] += 1
        print(f"   {today - lost[k].get('s', today):>3} d  {what:<22} {lost[k]['t']}")
        time.sleep(1)
    print("  checked:", dict(seen))
