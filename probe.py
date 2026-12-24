#!/usr/bin/env python3
"""Whiff Culture: the bot's own FlexyPe code on a spread of bottles from all three lists. Links are never printed."""
import collections, time
import perfume as pf

took, res = [], collections.Counter()


def one(w, p, v, how):
    t = time.time()
    try:
        url, got = pf.flexy_link(w, p, v)
    except Exception as e:
        url, got = None, repr(e)[:120]
    s = time.time() - t
    ok = bool(url) and got == pf.num(v["price"]) and url.startswith(f"{w['site']}/products/{p['handle']}?flx_s=")
    took.append(s)
    res["works" if ok else "doesn't"] += 1
    print(f"  {'ok ' if ok else 'BAD'} {s:.1f} s  {how}  {p['title']} [{pf.vname(v)}] alert {v['price']}, "
          f"checkout {got if url else 'none: ' + str(got)}")
    time.sleep(2)


for wid in ("whiff-partials", "whiff-flash", "whiff-testers"):
    w = next(x for x in pf.WATCHES if x["id"] == wid)
    for how, (prods, why), n in (("live list", pf.fetch(w), 7), ("cached page", pf.fetch_next(w), 2)):
        rows = [(p, [v for v in vs if v.get("available")]) for p, vs in pf.rows_of(w, prods or []).values()]
        many = sum(len(vs) > 1 for _, vs in rows)
        rows = sorted((x for x in rows if len(x[1]) == 1), key=lambda x: pf.num(x[1][0]["price"]) or 0)
        print(f"{wid}, {how}: {len(rows)} in stock with one size, {many} with more {why}")
        step = max(1, len(rows) // n)
        for p, vs in rows[step // 2::step][:n]:
            one(w, p, vs[0], how)
print(dict(res), f"| {min(took):.1f} to {max(took):.1f} s, typical {sorted(took)[len(took) // 2]:.1f} s")
