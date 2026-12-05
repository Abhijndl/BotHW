#!/usr/bin/env python3
"""Probe #95: Minifygram's new database address (Lovable Cloud) with the bot's own query."""
import gzip, json, re, time, urllib.error, urllib.parse, urllib.request

T0 = time.time()
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
HOST = "https://c--884ab011-b662-4149-932f-dec4b9cff1da-prod.lovable.cloud"
KEY = "sb_publishable_5YYoKI3Am1TRZNRhWEXZBA__rI4G18q"
SEL = ("id,slug,name,brand,scale,category,price_inr,mrp_inr,product_type,badge,is_active,updated_at,"
       "preorder_status,preorder_close_at,product_skus!product_skus_product_id_fkey(available)")
OLD_IDS = ["c54400b4-7b93-434f-8d78-b5cf97f72208", "a73a3be4-2022-46bb-9622-41eab9f9b9d5",
           "9d8c6ade-bec3-49a9-a0a7-464b5828a404", "e123aadb-d3c1-4d7e-9236-49093c722b6f"]


def log(*a):
    print(f"[{time.time() - T0:6.1f}s]", *a, flush=True)


def get(url, headers=None, timeout=40):
    h = {"User-Agent": UA, "Accept": "application/json", "Accept-Encoding": "gzip"}
    h.update(headers or {})
    t = time.time()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=timeout) as r:
            b, hd, code = r.read(), dict(r.headers), r.status
    except urllib.error.HTTPError as e:
        b, hd, code = e.read() or b"", dict(e.headers or {}), e.code
    except Exception as e:
        return 0, f"{type(e).__name__}: {e}", {}, time.time() - t
    if "gzip" in (hd.get("Content-Encoding") or "").lower():
        try:
            b = gzip.decompress(b)
        except Exception:
            pass
    return code, b.decode("utf-8", "replace"), hd, time.time() - t


pats = sorted({"*hot*wheel*", "*mini*gt*", "*kaido*", "*mattel*", "*matchbox*", "*majorette*"})
conds = [f"{c}.ilike.{p}" for p in pats for c in ("brand", "name")] + ["category.ilike.*trading*card*", "category.ilike.*tcg*"]
orf = "or=(" + ",".join(conds) + ")"
base = f"{HOST}/rest/v1/products?select={urllib.parse.quote(SEL, safe=',!()')}&is_active=eq.true&limit=2000&{orf}"
for label, hdr in (("apikey only", {"apikey": KEY}), ("apikey+bearer", {"apikey": KEY, "Authorization": f"Bearer {KEY}"})):
    c, t, h, dt = get(base, hdr, 60)
    log(f"[NEW] {label}: {c} {dt:.1f}s len={len(t)} range={h.get('Content-Range')} server={h.get('Server')} "
        f"cf={h.get('CF-Cache-Status')} sb={h.get('sb-gateway-version') or h.get('Sb-Gateway-Version')}")
    if c != 200:
        log("      body:", t[:500])
        continue
    rows = json.loads(t)
    ins = [r for r in rows if sum((s.get("available") or 0) for s in (r.get("product_skus") or [])) > 0]
    log(f"[NEW] rows={len(rows)} in stock={len(ins)} newest updated_at={max((r.get('updated_at') or '') for r in rows)}")
    ids = {r["id"] for r in rows}
    log(f"[NEW] old ids still there: {[i for i in OLD_IDS if i in ids]} / {len(OLD_IDS)}")
    for r in rows[:3]:
        log("[NEW] sample:", json.dumps(r)[:600])
wm = f"{HOST}/rest/v1/products?select=updated_at&is_active=eq.true&{orf}&order=updated_at.desc&limit=1"
c, t, h, dt = get(wm, {"apikey": KEY, "Authorization": f"Bearer {KEY}"}, 30)
log(f"[NEW] watermark: {c} {dt:.2f}s :: {t[:200]}")
c, t, h, dt = get(f"{HOST}/rest/v1/products?select=id&id=in.({','.join(OLD_IDS)})", {"apikey": KEY}, 30)
log(f"[NEW] old ids lookup: {c} :: {t[:400]}")
for i in range(3):
    c, t, h, dt = get(wm, {"apikey": KEY}, 30)
    log(f"[NEW] watermark again {i}: {c} {dt:.2f}s")
log("done")
