#!/usr/bin/env python3
"""Perfume deal alerts from five Indian perfume stores.

Watches partials, sales, testers and decants (Shopify collections) and sends a
Telegram message the moment something is listed or comes back in stock, plus a
note when one of the stores starts a new sale.

It runs in its own GitHub workflow (.github/workflows/perfume.yml), apart from
the Hot Wheels tracker: each run watches for PERFUME_MAX_RUN_S seconds, makes
sure the next run is queued, and keeps its memory (perfume.json) on the
perfume-state branch, so it never writes to main.
"""
import email.utils
import gzip
import hashlib
import html
import json
import os
import re
import signal
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

WHIFF = "https://www.whiffculture.com"
# its own product pages ask this Shopify store for stock; its cached pages lag up to an hour
WHIFF_SHOP = os.getenv("WHIFF_SHOP", "https://0dzeak-1m.myshopify.com").rstrip("/")
SCENTORIA = "https://www.scentoria.co.in"
SCENTIRA = "https://www.scentira.in"
SILLAGE = "https://www.sillageperfumes.in"
SOVEREIGN = "https://www.sovereignscents.in"
FHEAVEN = "https://www.fragranceheaven.in"
SPLASH = "https://splashfragrance.in"
TSS = "https://thescentstories.com"


def W(wid, store, site, coll, label, new, every, variants=None, gone=False, notes=False,
      kind="shopify", query="", search=None, match=None, page=None, pages=None, about=None, live=None):
    """One watched list. new: alert heading for a new item. variants: watch only the
    variants whose title matches (Scentira sells partials as a variant). gone: the
    list drops what sells out, so an in-stock item missing from it counts as sold out.
    notes: the store writes 'A floral, sweet ... fragrance' in its descriptions.
    kind: shopify, sovereign (its own /api/products), woo (WooCommerce Store API, through
    searches kept to names matching match, or a query), odoo (a shop page, query = its path)
    or next (a Next.js collection page, coll = its slug).
    page: the list for people. pages: read at most this many pages. about: summary text."""
    return {"id": wid, "store": store, "site": site, "coll": coll, "label": label, "new": new,
            "every": every, "variants": variants, "gone": gone, "notes": notes, "kind": kind,
            "query": query, "search": search, "match": match, "pages": pages, "about": about,
            "page": page or f"{site}/collections/{coll}", "live": live}


WATCHES = [
    W("whiff-partials", "Whiff Culture", WHIFF, "partial-bottles", "partials", "NEW PARTIAL", 2, notes=True, kind="next",
      live=f"{WHIFF_SHOP}/collections/partial-sale"),
    W("scentoria-partials", "Scentoria", SCENTORIA, "partials", "partials", "NEW PARTIAL", 15, gone=True),
    W("scentira-partials", "Scentira", SCENTIRA, "partials", "partials", "NEW PARTIAL", 20, variants=r"\bpartial\b"),
    W("sovereign-partials", "Sovereign Scents", SOVEREIGN, "", "partials", "NEW PARTIAL", 15, kind="sovereign",
      query="partials=only", page=f"{SOVEREIGN}/shop?collection=partials"),
    W("whiff-flash", "Whiff Culture", WHIFF, "sale", "flash sale", "NEW IN FLASH SALE", 30, notes=True, kind="next",
      live=f"{WHIFF_SHOP}/collections/flash-sale"),
    W("whiff-testers", "Whiff Culture", WHIFF, "testers", "testers", "NEW TESTER", 30, notes=True, kind="next",
      live=f"{WHIFF_SHOP}/collections/testers"),
    W("scentoria-deals", "Scentoria", SCENTORIA, "deals-of-the-week", "hot deals", "NEW HOT DEAL", 30),
    W("scentoria-festive", "Scentoria", SCENTORIA, "festive-sale", "festive sale", "NEW IN FESTIVE SALE", 30),
    W("scentira-offers", "Scentira", SCENTIRA, "new-offers", "offers", "NEW OFFER", 30),
    W("sillage-steals", "Sillage", SILLAGE, "clearance-sale", "clearance", "NEW IN CLEARANCE", 30),
    W("sillage-sale", "Sillage", SILLAGE, "sale", "sale", "NEW IN SALE", 30),
    W("sillage-decants", "Sillage", SILLAGE, "decants", "decants", "NEW DECANT", 60),
    W("scentoria-minis", "Scentoria", SCENTORIA, "minis", "miniatures", "NEW MINIATURE", 60, variants=r"\bminiature\b"),
    W("fheaven-minis", "The Fragrance Heaven", FHEAVEN, "miniatures", "miniatures", "NEW MINIATURE", 60),
    W("splash-minis", "Splash Fragrance", SPLASH, "", "miniatures", "NEW MINIATURE", 120, kind="woo",
      query="category=1922&orderby=date&order=desc", pages=1, about="newest 100 watched",
      page=f"{SPLASH}/product-category/official-miniatures/"),
    W("tss-minis", "The Scent Stories", TSS, "", "miniatures", "NEW MINIATURE", 120, kind="odoo",
      query="/shop/category/miniatures-58?order=create_date+desc&ppg=40", about="newest 40 watched",
      page=f"{TSS}/shop/category/miniatures-58"),
]
if os.getenv("PERFUME_WATCHES"):          # tests point the watcher at fake stores
    WATCHES = [W(**w) for w in json.loads(os.environ["PERFUME_WATCHES"])]

TG = os.getenv("TG_BASE", "https://api.telegram.org").rstrip("/")
IP_URL = os.getenv("PERFUME_IP_URL", "https://api.ipify.org")
GH_API = os.getenv("GH_API", "https://api.github.com").rstrip("/")
MAX_RUN = float(os.getenv("PERFUME_MAX_RUN_S", "1200"))
GUARD = float(os.getenv("PERFUME_GUARD_S", "120"))
XGUARD = float(os.getenv("PERFUME_XGUARD_S", "21600"))
FAIL_WARN = float(os.getenv("PERFUME_FAIL_WARN_S", "7200"))
GONE_EVERY = float(os.getenv("PERFUME_GONE_EVERY_S", "600"))   # recheck a page that has gone (404) this often
NUDGE_EVERY = float(os.getenv("PERFUME_NUDGE_S", "43200"))
BACKOFF = float(os.getenv("PERFUME_BACKOFF_S", "60"))
BACKOFF_FIRST = float(os.getenv("PERFUME_BACKOFF_FIRST_S", "15"))
REFUSED_WARN = float(os.getenv("PERFUME_REFUSED_WARN_S", "10800"))
NOTE_WAIT = float(os.getenv("PERFUME_NOTE_WAIT_S", "5"))
SALES_EVERY = float(os.getenv("PERFUME_SALES_EVERY_S", "900"))
SALES_FIRST = float(os.getenv("PERFUME_SALES_FIRST_S", "45"))
PUSH_EVERY = float(os.getenv("PERFUME_PUSH_EVERY_S", "300"))
PULL_RETRY = float(os.getenv("PERFUME_PULL_RETRY_S", "60"))
PULL_TRIES = int(os.getenv("PERFUME_PULL_TRIES", "4"))
PUSH_RETRY = float(os.getenv("PERFUME_PUSH_RETRY_S", "5"))
# The lists in FAST are read in a lane of their own, so a slow read elsewhere (a
# store with several pages) never holds them up. After a new or returning item
# there they're read every BURST_EVERY seconds for BURST_FOR — Whiff Culture
# adds its partials in waves of five to ten within a few minutes (14, 19, 20 Nov).
# (Probe #82 from GitHub, on the new site: the partials page is 48 KB and comes from
# the site's cache in 0.1–0.5 s; 50 reads 2 s apart all went through.) If a FAST
# list's store refuses this runner twice, the run hands over to a fresh one.
FAST = {x for x in re.split(r"[\s,;]+", os.getenv("PERFUME_FAST", "whiff-partials")) if x}
BURST_EVERY = float(os.getenv("PERFUME_BURST_EVERY_S", "1.5"))
BURST_FOR = float(os.getenv("PERFUME_BURST_FOR_S", "900"))
NEXT_FULL = float(os.getenv("PERFUME_NEXT_FULL_S", "120"))
STAY = float(os.getenv("PERFUME_BURST_STAY_S", "0"))   # stay past MAX_RUN while news is fresh; 0 = off
STAY_NEWS = float(os.getenv("PERFUME_BURST_STAY_NEWS_S", "120"))
LOCK = threading.RLock()
SEND_GAP = float(os.getenv("PERFUME_SEND_GAP_S", "1.1"))
STATE = os.getenv("PERFUME_STATE", "perfume.json")
BRANCH = os.getenv("PERFUME_STATE_BRANCH", "").strip()
STOP = os.getenv("PERFUME_STOP", ".perfume_stop")
DONE = os.getenv("PERFUME_DONE", ".perfume_done")
TOKEN = os.getenv("PERFUME_BOT_TOKEN", "").strip()
CHAT = os.getenv("PERFUME_CHAT_ID", "").strip()
HW_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
HW_CHATS = [c for c in re.split(r"[\s,;]+", os.getenv("TELEGRAM_CHAT_ID", "")) if c]
HW_CHAT = next((c for c in HW_CHATS if re.fullmatch(r"\d+", c)), HW_CHATS[0] if HW_CHATS else "")
REPO = os.getenv("GITHUB_REPOSITORY", "")
RUN_ID = os.getenv("GITHUB_RUN_ID", "")
WF = os.getenv("GITHUB_WORKFLOW_REF", "").split("@")[0].rsplit("/", 1)[-1] or "perfume.yml"
CHAIN = os.getenv("PERFUME_CHAIN", "1" if os.getenv("GITHUB_ACTIONS") == "true" else "0") == "1"
REFUSED = ("HTTP 429", "HTTP 403")
HANDOFF_WINDOW, HANDOFF_MAX = 1800, 3
SOLD_CONFIRM = 2
BULK = 5
BULK_ROWS = 25
PAGE = 250
MAX_PAGES = 8
KEEP_DAYS = 30
SALE_RE = re.compile(r"\b(sales?|clearance|deals?|flash|offers?|steals?|black\s*friday|cyber\s*monday)\b", re.I)
SALE_SKIP = re.compile(r"^cs-|exclud|eligible", re.I)
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36")
_dest = []
_dest_at = [0.0]
_last_send = [0.0]
_last_err = [None]
_last_msg = [None]   # (token, chat, message id) of the last message sent
_pushed = [None]
_outbox = []
_can_push = [True]
_page = {}           # watch id → (when the site made the page, products, read at)


def log(msg):
    print(time.strftime("%H:%M:%S"), "[perfume]", msg, flush=True)


def hm(ts):
    return time.strftime("%H:%M", time.gmtime(ts + 19800))


def host(site):
    return urllib.parse.urlparse(site).netloc


# ── reading the stores ───────────────────────────────────────────────────────
LANG = "en-IN,en;q=0.9"      # Shopify's bot check refuses reads without a language (since 30 Dec, at times)


def get(url, timeout=10, accept="application/json", headers=None, info=None):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": accept, "Accept-Encoding": "gzip",
                                               "Accept-Language": LANG, **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            code, data, enc = r.status, r.read(), r.headers.get("Content-Encoding", "")
            if info is not None:
                info.update(r.headers.items())
    except urllib.error.HTTPError as e:
        return e.code, ""
    if "gzip" in enc.lower():
        data = gzip.decompress(data)
    return code, data.decode("utf-8", "replace")


def read_json(url):
    try:
        code, body = get(url)
    except Exception as e:
        return None, type(e).__name__
    if code != 200:
        return None, f"HTTP {code}"
    try:
        return json.loads(body), ""
    except ValueError:
        return None, "not the usual product list"


def fetch_sovereign(w):
    out = []
    for page in range(1, MAX_PAGES + 1):
        d, why = read_json(f"{w['site']}/api/products?{w['query']}&limit=1000&page={page}&_={int(time.time() * 1000)}")
        if d is None:
            return None, why
        ps = d.get("products") if isinstance(d, dict) and d.get("success") is not False else None
        if not isinstance(ps, list):
            return None, "not the usual product list"
        for p in ps:
            if not isinstance(p, dict) or not p.get("_id") or not isinstance(p.get("name"), str):
                continue
            av = bool(p.get("inStock")) and not p.get("manuallyDisabled")
            title, brand = p["name"].strip(), str(p.get("brand") or "").strip()
            if brand and not title.lower().startswith(brand.lower()):
                title = f"{brand} {title}"
            sizes = [x for x in p.get("sizes") or [] if isinstance(x, dict)]
            vs = [{"id": f"{p['_id']}-{i}", "title": str(x.get("size") or ""), "price": x.get("price"), "available": av}
                  for i, x in enumerate(sizes)] or [{"id": p["_id"], "title": "", "price": None, "available": av}]
            out.append({"id": p["_id"], "title": title, "url": f"{w['site']}/product/{p['_id']}", "variants": vs})
        if not (d.get("pagination") or {}).get("hasMore"):
            break
    return out, ""


def fetch_woo(w):
    out, seen = [], set()
    asks = [f"search={urllib.parse.quote(t)}" for t in w.get("search") or []] or [w.get("query") or ""]
    for ask in asks:
        for page in range(1, (w.get("pages") or MAX_PAGES) + 1):
            d, why = read_json(f"{w['site']}/wp-json/wc/store/v1/products?per_page=100&page={page}"
                               f"&{ask}&_={int(time.time() * 1000)}")
            if d is None:
                return None, why
            if not isinstance(d, list):
                return None, "not the usual product list"
            for p in d:
                if not isinstance(p, dict) or not p.get("id") or p["id"] in seen:
                    continue
                title = html.unescape(str(p.get("name") or "")).strip()
                if not title or (w.get("match") and not re.search(w["match"], title, re.I)):
                    continue
                seen.add(p["id"])
                pr = p.get("prices") or {}
                unit = 10 ** int(num(pr.get("currency_minor_unit")) or 0)
                price, was = num(pr.get("price")), num(pr.get("regular_price"))
                v = {"id": p["id"], "title": "", "available": bool(p.get("is_in_stock")),
                     "price": price / unit if price is not None else None,
                     "compare_at_price": was / unit if was is not None else None}
                out.append({"id": p["id"], "title": title, "url": p.get("permalink") or f"{w['site']}/?p={p['id']}",
                            "variants": [v]})
            if len(d) < 100:
                break
    return out, ""


def money(s):
    return num(s.replace(",", "")) if s else None


def fetch_odoo(w):
    try:
        code, body = get(f"{w['site']}{w['query']}", timeout=20, accept="text/html")
    except Exception as e:
        return None, type(e).__name__
    if code != 200:
        return None, f"HTTP {code}"
    cards = re.split(r'<form[^>]+class="[^"]*oe_product_cart', body)[1:]
    if not cards:
        return None, "not the usual product list"
    out = []
    for c in cards:
        tid = re.search(r'name="product_template_id"[^>]*value="(\d+)"', c)
        href = re.search(r'itemprop="url"[^>]*href="([^"?#]+)', c)
        title = re.search(r'itemprop="name"[^>]*content="([^"]*)"', c)
        if not (tid and href and title):
            continue
        price = re.search(r'oe_currency_value">([\d,.]+)<', c)
        was = re.search(r'<del[^>]*>(?:(?!</del>).)*?oe_currency_value">([\d,.]+)<', c, re.S)
        stock = re.search(r'itemprop="availability"[^>]*href="[^"]*/(\w+)"', c)
        v = {"id": tid.group(1), "title": "", "available": not stock or stock.group(1) == "InStock",
             "price": money(price and price.group(1)), "compare_at_price": money(was and was.group(1))}
        out.append({"id": tid.group(1), "title": html.unescape(title.group(1)).strip(),
                    "url": w["site"] + href.group(1), "variants": [v]})
    return out, ""


def gid(x):
    return str(x or "").rsplit("/", 1)[-1]


def plain(x):
    return None if isinstance(x, str) and x.startswith("$") else x


def page_products(body):
    """The list a Next.js page hands to the browser ("initialProducts")."""
    i = body.find('"initialProducts":')
    if i < 0:            # full page: same data inside its script strings
        body = "".join(json.loads(f'"{s}"') for s in re.findall(r'self\.__next_f\.push\(\[1,"((?:[^"\\]|\\.)*)"\]\)', body))
        i = body.find('"initialProducts":')
    if i < 0:
        return None
    arr, _ = json.JSONDecoder().raw_decode(body, i + len('"initialProducts":'))
    return arr if isinstance(arr, list) else None


def made(h):
    """When the site made the cached page it sent: its Date, or now minus Age on pages
    whose Date is just the time of sending."""
    try:
        return min(email.utils.parsedate_to_datetime(h.get("Date")).timestamp(), time.time() - int(h.get("Age") or 0))
    except Exception:
        return None


def stamp(url, headers):
    """When the cached page the site would send was made, for a few hundred bytes."""
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": UA, **headers})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return made(r.headers) if r.status == 200 else None
    except Exception:
        return None


def fetch_next(w):
    """Whiff Culture's new site (since 24 Nov); the page is downloaded only when it changes."""
    url, hd = f"{w['site']}/collections/{w['coll']}", {"RSC": "1"}
    last = _page.get(w["id"])
    if last and last[0] and time.time() - last[2] < NEXT_FULL:
        m = stamp(url, hd)
        if m is not None and m <= last[0] + 2:         # same page, or an older copy
            return last[1], ""
    info = {}
    try:            # no cache-buster: read the site's cache like any visitor
        code, body = get(url, timeout=15, accept="text/x-component", headers=hd, info=info)
    except Exception as e:
        return None, type(e).__name__
    if code != 200:
        return None, f"HTTP {code}"
    try:
        ps = page_products(body)
    except ValueError:
        ps = None
    if ps is None:
        return None, "not the usual product list"
    out = []
    for p in ps:
        if not isinstance(p, dict) or not isinstance(p.get("name"), str):
            continue
        pid, slug = gid(p.get("shopifyId")) or str(p.get("slug") or ""), plain(p.get("slug"))
        if not pid:
            continue
        title, brand = p["name"].strip(), str(plain(p.get("brand")) or "").strip()
        if brand and not title.lower().startswith(brand.lower()):
            title = f"{brand} {title}"
        vs = [{"id": gid(v.get("shopifyVariantId") or v.get("id")), "title": str(plain(v.get("size")) or ""),
               "price": num(plain(v.get("price"))), "compare_at_price": num(plain(v.get("originalPrice"))),
               "available": v.get("inStock") is True} for v in p.get("variants") or [] if isinstance(v, dict)]
        acc = [a["name"] for a in p.get("accords") or [] if isinstance(a, dict) and isinstance(a.get("name"), str)]
        out.append({"id": pid, "title": title, "handle": slug, "variants": vs, "scent": ", ".join(acc[:3]).lower(),
                    "url": f"{w['site']}/products/{slug}" if slug else w["page"]})
    m = made(info)
    if last and last[0] and m is not None:
        if m < last[0] - 2 and time.time() - last[2] < 300:
            log(f"{w['id']}: the site sent an older copy of this page ({info.get('Date')}); kept the newer one")
            return last[1], ""
        if m > last[0] + 2:
            log(f"{w['id']}: the site remade this page {max(0, int(time.time() - m))} s ago")
    _page[w["id"]] = (m, out, time.time())
    return out, ""


# off by default: >0 skips a back-in-stock alert this soon after the item's last alert
QUIET_BACK = float(os.getenv("PERFUME_QUIET_BACK_S", "0"))
QUIET_SHADOW = float(os.getenv("PERFUME_QUIET_SHADOW_S", "3600"))   # only logs what it would skip
# off by default: >0 asks Whiff Culture's checkout about a bottle back this soon after selling out
BACK_ASK = float(os.getenv("PERFUME_BACK_ASK_S", "0"))
BACK_HOLD = float(os.getenv("PERFUME_BACK_HOLD_S", "60"))    # listed in stock this long: sent whatever it says
BACK_WAIT = 5        # no answer by then: sent
GONE = "sold out there already"
_asked = {}          # handle → (asked at, answer, None while waiting)
LIVE_TRUST = float(os.getenv("PERFUME_LIVE_TRUST_S", "21600"))
LIVE_REST = float(os.getenv("PERFUME_LIVE_REST_S", "60"))
_live_fail = {}       # watch id → when the live read last failed (for the log)
_live_refused = {}    # watch id → refusals in a row (counts toward a hand-over)
_live_rest = {}       # watch id → no live reads until then, after a refusal


def fetch_live(w):
    """The store's live Shopify list; items keep the handles the page reader uses."""
    out = []
    for page in range(1, MAX_PAGES + 1):
        try:
            # asked with a language but no country, Shopify calls everything unavailable (27 Dec)
            code, body = get(f"{w['live']}/products.json?limit={PAGE}&page={page}&country=IN"
                             f"&_={int(time.time() * 1000)}", timeout=12)
        except Exception as e:
            return None, type(e).__name__
        if code != 200:
            return None, f"HTTP {code}"
        try:
            prods = json.loads(body)["products"]
            assert isinstance(prods, list)
        except Exception:
            return None, "not the usual product list"
        for p in prods:
            if isinstance(p, dict) and p.get("handle") and isinstance(p.get("title"), str):
                out.append({**p, "id": p["handle"], "url": f"{w['site']}/products/{p['handle']}", "_live": True})
        if len(prods) < PAGE:
            break
    return (out, "") if out else (None, "empty list")


# off by default: 1 reads Whiff through Shopify's public shop API while its list is unreadable
API_BACKUP = os.getenv("PERFUME_API_BACKUP", "0") == "1"
API_PATH = "/api/2026-10/graphql.json"
API_UA = "perfume-restock-watcher/1.0 (personal stock alerts)"      # made for programs, so it says what it is
API_QUERY = """query($coll: String!, $after: String) @inContext(country: IN) { collection(handle: $coll) {
  products(first: 250, after: $after) { pageInfo { hasNextPage endCursor } nodes { handle title description(truncateAt: 500)
    variants(first: 20) { nodes { id title availableForSale price { amount } compareAtPrice { amount } } } } } } }"""


def fetch_api(w):
    """The same list as fetch_live, from the API Shopify opens to anyone's programs (no token)."""
    shop, coll = w["live"].split("/collections/", 1)
    out, after = [], None
    for _ in range(MAX_PAGES):
        try:
            code, d = post_json(shop + API_PATH, {"query": API_QUERY, "variables": {"coll": coll, "after": after}}, API_UA)
            if code != 200:
                return None, f"HTTP {code}"
            got = d["data"]["collection"]["products"]
            for p in got["nodes"]:
                vs = [{"id": int(gid(v["id"])), "title": v["title"], "price": v["price"]["amount"],
                       "compare_at_price": (v.get("compareAtPrice") or {}).get("amount"),
                       "available": v["availableForSale"]} for v in p["variants"]["nodes"]]
                out.append({"id": p["handle"], "handle": p["handle"], "title": p["title"], "variants": vs,
                            "body_html": p.get("description") or "", "url": f"{w['site']}/products/{p['handle']}", "_live": True})
            after = got["pageInfo"]["endCursor"] if got["pageInfo"]["hasNextPage"] else None
        except (KeyError, TypeError, ValueError):
            return None, "not the usual product list"
        except Exception as e:
            return None, type(e).__name__
        if not after:
            break
    return (out, "") if out else (None, "empty list")


def fetch(w):
    if w.get("kind") == "next":
        if w.get("live"):
            got = fetch_live(w) if time.time() >= _live_rest.get(w["id"], 0) else (None, "resting after a refusal")
            if got[0] is not None:
                _live_fail.pop(w["id"], None)
                _live_refused.pop(w["id"], None)
                return got
            if got[1] in REFUSED:
                _live_refused[w["id"]] = _live_refused.get(w["id"], 0) + 1
                _live_rest[w["id"]] = time.time() + LIVE_REST
            if API_BACKUP:
                prods, why = fetch_api(w)
                if prods is not None:
                    _live_refused.pop(w["id"], None)       # still reading, so no hand-over
                    if time.time() - _live_fail.get(w["id"], 0) > 300:
                        log(f"{w['id']}: list unreadable ({got[1]}); reading Shopify's public API instead")
                        _live_fail[w["id"]] = time.time()
                    return prods, ""
                log(f"{w['id']}: Shopify's public API unreadable too ({why})")
            if time.time() - _live_fail.get(w["id"], 0) > 300:
                log(f"{w['id']}: live stock unreadable ({got[1]}); using the site's own list")
                _live_fail[w["id"]] = time.time()
            # the site itself is Shopify since 27 Dec: same list, other host
            prods, why = fetch_live({**w, "live": w["site"] + "/collections/" + w["live"].split("/collections/", 1)[1]})
            # no Next.js page fallback: it can't read the Shopify theme and hid this read's 429/403
            return ([{**p, "_page": True} for p in prods] if prods is not None else None), why
        return fetch_next(w)
    if w.get("kind") == "odoo":
        return fetch_odoo(w)
    if w.get("kind") == "sovereign":
        return fetch_sovereign(w)
    if w.get("kind") == "woo":
        return fetch_woo(w)
    out = []
    for page in range(1, MAX_PAGES + 1):
        url = (f"{w['site']}/collections/{w['coll']}/products.json"
               f"?limit={PAGE}&page={page}&_={int(time.time() * 1000)}")
        try:
            code, body = get(url)
        except Exception as e:
            return None, type(e).__name__
        if code != 200:
            return None, f"HTTP {code}"
        try:
            prods = json.loads(body)["products"]
            assert isinstance(prods, list)
        except Exception:
            return None, "not the usual product list"
        out += [p for p in prods if isinstance(p, dict) and p.get("id") and isinstance(p.get("title"), str)]
        if len(prods) < PAGE:
            break
    if not out and w["coll"]:
        # a deleted collection still answers products.json with an empty list
        try:
            code, _ = get(f"{w['site']}/collections/{w['coll']}.json?_={int(time.time() * 1000)}")
        except Exception:
            code = 0
        if code == 404:
            return None, "HTTP 404"
    return out, ""


def rows_of(w, prods):
    """{key: (product, variants)} — one row per product, or per matching variant."""
    out = {}
    for p in prods:
        vs = [v for v in p.get("variants") or [] if isinstance(v, dict)]
        if w.get("variants"):
            for v in vs:
                if v.get("id") and re.search(w["variants"], str(v.get("title") or ""), re.I):
                    out[f"{p['id']}:{v['id']}"] = (p, [v])
        else:
            out[str(p["id"])] = (p, vs)
    return out


def available(vs):
    return any(v.get("available") for v in vs)


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def low_price(vs):
    prices = [num(v.get("price")) for v in ([v for v in vs if v.get("available")] or vs)]
    prices = [p for p in prices if p is not None]
    return min(prices) if prices else None


def rupees(v):
    if v is None:
        return ""
    return f"₹{v:,.0f}" if float(v).is_integer() else f"₹{v:,.2f}"


def vname(v):
    t = str(v.get("title") or "").strip()
    return "" if t.lower() == "default title" else t


def offer_text(vs):
    """'20 ML · ₹989', '₹2,950 (was ₹4,200, −30%)', or up to three sizes with prices."""
    pool = [v for v in vs if v.get("available")] or vs

    def price(v, single):
        pr, was = num(v.get("price")), num(v.get("compare_at_price"))
        if pr is None:
            return ""
        s = rupees(pr)
        if was and was > pr * 1.02:
            off = round(100 * (1 - pr / was))
            s += f" (was {rupees(float(round(was)))}, −{off}%)" if single else f" (−{off}%)"
        return s
    if len(pool) == 1:
        return " · ".join(x for x in (vname(pool[0]), price(pool[0], True)) if x)
    parts = [" ".join(x for x in (vname(v), price(v, False)) if x) for v in pool[:3]]
    if len(pool) > 3:
        parts.append(f"+{len(pool) - 3} more")
    return " · ".join(x for x in parts if x)


def accords(p):
    if p.get("scent"):
        return p["scent"]
    text = re.sub(r"<[^>]+>", " ", p.get("body_html") or "")
    m = re.search(r"\bAn?\s+([a-z][a-z ,&-]{2,60}?)\s+fragrance\b", text)
    return m.group(1).strip() if m else ""


def link(w, p, vs):
    if p.get("url"):
        return p["url"]
    url = f"{w['site']}/products/{p.get('handle')}"
    return f"{url}?variant={vs[0]['id']}" if w.get("variants") and vs else url


CHECKOUT = os.getenv("PERFUME_CHECKOUT", "true").lower() == "true"
# off by default: 1 adds Whiff Culture's own checkout (FlexyPe) to its alerts
FLEXY = os.getenv("PERFUME_FLEXY2", "0") == "1"      # new name: the old one was left on in the workflow
FLEXY_SHADOW = os.getenv("PERFUME_FLEXY_SHADOW", "1") == "1"   # only makes the link and logs if it works
FLEXY_API = os.getenv("FLEXY_API", "https://api.flexype.in").rstrip("/")
FLEXY_REST = 600      # no new links for this long after a refusal
_flexy_rest = [0.0]   # the stock question
_link_rest = [0.0]    # the FlexyPe link, apart so it can't pause the stock question
# codes per shop, e.g. "scentoria.co.in=CODE,www.scentira.in=CODE2"
CODES = {k.strip().lower().removeprefix("www."): re.sub(r"[^A-Za-z0-9_-]", "", v)
         for k, _, v in (x.partition("=") for x in re.split(r"[\s,;]+", os.getenv("PERFUME_CODES", "")) if "=" in x)}


def checkout(w, vs):
    """Shopify cart link: one tap adds the bottle and opens checkout."""
    if not CHECKOUT or (w.get("kind") != "shopify" and not w.get("live")):
        return ""
    live = [v for v in vs if v.get("available") and v.get("id")]
    if len(live) != 1:
        return ""
    shop = w["live"].split("/collections/")[0] if w.get("live") else w["site"]
    code = CODES.get(urllib.parse.urlparse(w["site"]).netloc.lower().removeprefix("www."), "")
    return (f"⚡ checkout: {shop}/cart/{live[0]['id']}:1"
            + (f"?discount={urllib.parse.quote(code)}" if code else ""))


def post_json(url, body, ua=UA):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={
        "User-Agent": ua, "Accept": "application/json", "Accept-Language": LANG, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            code, raw = r.status, r.read()
    except urllib.error.HTTPError as e:
        code, raw = e.code, e.read()
    try:
        d = json.loads(raw)
    except ValueError:
        d = None
    return code, d if isinstance(d, dict) else {}


def one_bottle(w, p, vs):
    """What Whiff Culture's checkout can be asked about: the size in stock, if there's just one."""
    live = [v for v in vs if v.get("available") and v.get("id")]
    return live[0] if w.get("kind") == "next" and len(live) == 1 and p.get("handle") else None


def flexy_link(w, p, v):
    """The site's own Buy Now for this one bottle: (link, total it shows) or (None, why not)."""
    def no(why):
        if why in REFUSED:
            _link_rest[0] = time.time() + FLEXY_REST
        return None, why
    code, d = post_json(f"{FLEXY_API}/v1/public/session", {"data": {       # the id is enough: nothing asked of Whiff
        "shop_domain": urllib.parse.urlparse(w["live"]).netloc, "items": [{"variant_id": v["id"], "quantity": 1}],
        "attributes": {}, "note": "", "country_code": "IN", "redirect_url": f"{w['site']}/products/{p['handle']}"}})
    data = d.get("data")
    sid = str(data.get("session_id") or "") if isinstance(data, dict) else ""
    if not re.fullmatch(r"[\w-]{8,128}", sid):
        return no(f"HTTP {code}" if code != 200 else "no session")
    s, why = read_json(f"{FLEXY_API}/v1/public/session/{sid}?source=CHECKOUT")
    data = (s or {}).get("data") or {}
    # bigger orders also get a free vial, so look for the bottle
    it = next((x for x in data.get("items") or [] if str(x.get("variant_id")) == str(v["id"])), None)
    if it is None:
        return no(why or "it opened without this bottle")
    if it.get("out_of_stock"):
        return None, GONE
    return f"{w['site']}/products/{p['handle']}?flx_s={sid}", num((data.get("pricing") or {}).get("total_payable"))


def stock_says(w, v):
    """Since 27 Dec Whiff is a Shopify theme: adding the bottle to a fresh cart tells if it's really there."""
    code, d = post_json(f"{w['site']}/cart/add.js", {"items": [{"id": v["id"], "quantity": 1}]})
    if f"HTTP {code}" in REFUSED:
        _flexy_rest[0] = time.time() + FLEXY_REST
    if code == 200 and d.get("items"):
        return "in stock"
    why = str(d.get("description") or d.get("message") or "")
    if code == 422 and re.search(r"sold out|out of stock", why, re.I):
        return GONE
    return f"HTTP {code}"


def name(w, p, vs):
    t = p["title"].strip()
    return f"{t} ({vname(vs[0])})" if w.get("variants") and vs and vname(vs[0]) else t


def alert_text(w, kind, p, vs, flexy=""):
    head = (f"🧴 {w['new']} · {w['store']}" if kind == "new"
            else f"🧴 BACK IN STOCK · {w['store']} {w['label']}")
    info = " · ".join(x for x in (offer_text(vs), accords(p) if w.get("notes") else "") if x)
    fast = [checkout(w, vs)]
    if flexy:
        fast = [f"⚡ FlexyPe checkout: {flexy}", fast[0].replace("⚡ checkout:", "⚡ Cashfree or Razorpay checkout:")]
    return "\n".join(x for x in (head, p["title"].strip(), info, link(w, p, vs), *fast) if x)


def bulk_text(w, ev):
    fresh = all(k == "new" for k, _, _, _ in ev)
    head = (f"🧴 {len(ev)} new in {w['store']} {w['label']}:" if fresh
            else f"🧴 {len(ev)} listed or back in stock · {w['store']} {w['label']}:")
    rows = [f"• {name(w, p, vs)} — {rupees(low_price(vs))}" + ("" if fresh or k == "new" else " (back)")
            + f"\n  {link(w, p, vs)}" for k, _, p, vs in ev[:BULK_ROWS]]
    if len(ev) > BULK_ROWS:
        rows.append(f"…and {len(ev) - BULK_ROWS} more: {w['page']}")
    return head + "\n" + "\n".join(rows)


# ── memory ───────────────────────────────────────────────────────────────────
def wstate(st, w):
    return st["w"].setdefault(w["id"], {"items": {}})


def ask_checkout(w, p, v, at, gap, was):
    t0 = time.time()
    try:
        said = stock_says(w, v)
    except Exception as e:
        said = type(e).__name__
    took = time.time() - t0
    _asked[p["handle"]] = (at, said)
    if said != was:
        log(f"{w['id']}: {'not sent: ' if said == GONE and took < BACK_WAIT else ''}back {gap:.0f} s after selling out, "
            f"the shop's checkout says {said} ({took:.1f} s): {p['title'].strip()}")


def hold_back(w, it, p, vs, now):
    """True while a bottle back seconds after selling out still needs the shop's checkout to agree."""
    v = one_bottle(w, p, vs)
    fresh = it.get("bk") or now - it.get("off", 0) < BACK_ASK
    if not (BACK_ASK and fresh and v) or time.time() < _flexy_rest[0]:
        return False
    since = it.setdefault("bk", now)
    at, said = _asked.get(p["handle"], (0, None))
    if at < since or (said == GONE and now - at >= 3):       # first look, or look again
        at, said = now, said if at >= since else None
        _asked[p["handle"]] = (at, said)
        threading.Thread(target=ask_checkout, args=(w, p, v, at, now - it.get("off", 0), said),
                         name="flexy", daemon=True).start()
    if (said is None and now - at < BACK_WAIT) or (said == GONE and now - since < BACK_HOLD):
        return True
    if said in (None, GONE):
        why = "the shop's checkout didn't answer" if said is None else f"still listed after {now - since:.0f} s"
        log(f"{w['id']}: {why}, sending it: {p['title'].strip()}")
    return False


def check(st, w, now, got=None):
    """Read one list (or use the read in `got`); returns (events, '') or (None, why it failed)."""
    prods, why = got if got is not None else fetch(w)
    if prods is None:
        return None, why
    ws = wstate(st, w)
    rs = rows_of(w, prods)
    items = ws["items"]
    first = not ws.get("learnt")
    if not first and ws.get("n", 0) >= 10 and len(rs) < 0.5 * ws["n"]:
        ws["low"] = ws.get("low", 0) + 1
        if ws["low"] < 3:          # a short read now and then is ignored; three in a row is the new normal
            log(f"{w['id']}: only {len(rs)} in this read (was {ws['n']}); ignored")
            return [], ""
    ws["low"] = 0
    ws["n"] = len(rs)
    page_only = bool(rs) and all(p.get("_page") for p, _ in rs.values())
    if w.get("live") and rs and not page_only:
        ws["live_at"] = now
    held = page_only and now - ws.get("live_at", 0) < LIVE_TRUST     # cached page can't overrule recent live stock
    today = int(now // 86400)
    was_in = {k for k, it in items.items() if it.get("a")}
    mass_check(w, rs, items, was_in, first)
    ev = []
    for key, (p, vs) in rs.items():
        av, pr = available(vs), low_price(vs)
        it = items.get(key)
        if held and it is not None:
            continue
        if it is None:
            items[key] = {"t": p["title"].strip()[:60], "a": av, "in": first or av, "p": pr, "s": today}
            if av and not first:
                items[key]["al"] = now
                ev.append(("new", key, p, vs))
            continue
        it["t"], it["p"], it["s"] = p["title"].strip()[:60], pr, today
        if av:
            it.pop("so", None)
            if not it["a"]:
                kind = "back" if it.get("in") else "new"
                if kind == "back" and hold_back(w, it, p, vs, now):
                    continue
                it.pop("bk", None)
                it["a"] = it["in"] = True
                ago = now - it.get("al", 0)
                if ago >= GUARD:
                    if kind == "back" and ago < QUIET_BACK:
                        log(f"{w['id']}: back again {int(ago // 60)} min after its last alert, not sent: {p['title']}")
                        continue
                    if kind == "back" and ago < QUIET_SHADOW:
                        log(f"{w['id']}: shadow: quiet-back would skip ({int(ago // 60)} min after last alert): {p['title']}")
                    it["al"] = now
                    ev.append((kind, key, p, vs))
        else:
            if it.pop("bk", None):      # only a flicker
                it["off"] = now
            if it["a"]:
                it["so"] = it.get("so", 0) + 1
                if it["so"] >= SOLD_CONFIRM:
                    it["a"], it["off"] = False, now
                    it.pop("so", None)
                    log(f"{w['id']}: sold out: {it['t']}")
    if w.get("gone") and not first and was_in and len(rs) >= 0.6 * len(was_in):
        for key in was_in - set(rs):          # dropped from a list that drops what sells out
            it = items[key]
            it["so"] = it.get("so", 0) + 1
            if it["so"] >= SOLD_CONFIRM:
                it["a"], it["off"] = False, now
                it.pop("so", None)
                log(f"{w['id']}: sold out: {it['t']}")
    for key in [k for k, it in items.items() if today - it.get("s", today) > KEEP_DAYS]:
        del items[key]
    if first:
        ws["learnt"] = True
        log(f"{w['id']}: learnt {len(rs)} ({sum(1 for _, vs in rs.values() if available(vs))} in stock)")
    return ev, ""


MASS_MIN = int(os.getenv("PERFUME_MASS_MIN", "20"))      # shadow only: logs a read that sells out most of a list


def mass_check(w, rs, items, was_in, first):
    if first or len(was_in) < MASS_MIN:
        return
    off = [k for k in was_in if k in rs and not available(rs[k][1])]
    if len(off) >= 0.8 * len(was_in):
        log(f"shadow: {w['id']}: {len(off)} of {len(was_in)} in stock read sold out at once; a mass-sell-out guard would ignore this read")


REPAIR_1227 = (1798388220, 1798388460)      # 27 Dec 16:17–16:21 UTC: the Accept-Language misread


def repair_1227(st):
    """Once: put back what the 27 Dec misread marked sold out, so the fix doesn't send them all as back."""
    if st.get("repair_1227"):
        return
    n = 0
    for wid in ("whiff-partials", "whiff-flash", "whiff-testers"):
        for it in st["w"].get(wid, {}).get("items", {}).values():
            if not it.get("a") and REPAIR_1227[0] <= it.get("off", 0) <= REPAIR_1227[1]:
                it["a"] = it["in"] = True
                it.pop("off", None)
                n += 1
    st["repair_1227"] = n or 1
    if n:
        log(f"put back {n} Whiff Culture items the 27 Dec misread marked sold out")


def load():
    try:
        with open(STATE, encoding="utf-8") as f:
            st = json.load(f)
        assert isinstance(st, dict)
    except (OSError, ValueError, AssertionError):
        st = {}
    if "items" in st and "w" not in st:      # memory from the first version: Whiff Culture partials only
        items = st.pop("items") or {}
        st["w"] = {"whiff-partials": {"items": items, "n": st.pop("n", len(items)), "learnt": bool(items),
                                      "fail_since": st.pop("fail_since", None),
                                      "fail_warned": st.pop("fail_warned", False)}}
        if st.get("hello"):
            st["cover"] = ["whiff-partials"]
    st.setdefault("w", {})
    st["v"] = 2
    repair_1227(st)
    return st


def dump(st):
    return json.dumps(st, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode("utf-8")


def save(st):
    tmp = STATE + ".tmp"
    with open(tmp, "wb") as f:
        f.write(dump(st))
    os.replace(tmp, STATE)


def git(args, data=None, env=None):
    try:
        r = subprocess.run(["git", *args], input=data, capture_output=True, timeout=60,
                           env={**os.environ, **(env or {})})
        return r.returncode, r.stdout, r.stderr.decode("utf-8", "replace").strip()
    except Exception as e:
        return 1, b"", repr(e)


def pull(tries=PULL_TRIES):
    """Copy perfume.json from the state branch. False: couldn't read it — then the run
    waits for it (no alerts, no saving), so a GitHub hiccup can't wipe the memory or
    bring back old news."""
    if not BRANCH:
        return True
    err = ""
    for attempt in range(tries):
        if attempt:
            time.sleep(5)
        rc, _, err = git(["fetch", "-q", "--depth=1", "origin", f"+refs/heads/{BRANCH}:refs/perfume/state"])
        if rc == 0:
            rc, data, err = git(["show", "refs/perfume/state:perfume.json"])
            if rc == 0:
                with open(STATE, "wb") as f:
                    f.write(data)
                _pushed[0] = data
            else:
                log(f"the {BRANCH} branch has no perfume.json: starting fresh")
            return True
        if "couldn't find remote ref" in err:
            log(f"no {BRANCH} branch yet: starting fresh")
            return True
    log(f"couldn't read the {BRANCH} branch ({err[:160]})")
    return False


def push(st, why):
    if not BRANCH or not _can_push[0]:
        return True
    with LOCK:
        data = dump(st)
    if data == _pushed[0]:
        return True
    rc, blob, err = git(["hash-object", "-w", "--stdin"], data)
    if rc == 0:
        rc, tree, err = git(["mktree"], b"100644 blob " + blob.strip() + b"\tperfume.json\n")
    if rc == 0:
        ident = {"GIT_AUTHOR_NAME": "github-actions", "GIT_AUTHOR_EMAIL": "actions@github.com",
                 "GIT_COMMITTER_NAME": "github-actions", "GIT_COMMITTER_EMAIL": "actions@github.com"}
        rc, commit, err = git(["commit-tree", tree.decode().strip(), "-m", "perfume state [skip ci]"], env=ident)
    if rc == 0:
        rc, _, err = git(["push", "-q", "-f", "origin", f"{commit.decode().strip()}:refs/heads/{BRANCH}"])
    if rc == 0:
        _pushed[0] = data
        log(f"saved ({why})")
        return True
    log(f"couldn't save to {BRANCH}: {err[:160]}")
    return False


def final_push(st, tries=3):
    # last save of the run; retry, the next run starts from it
    for i in range(tries):
        if i:
            time.sleep(PUSH_RETRY)
        if push(st, "end of run"):
            return True
    return False


# ── keeping the runs going ───────────────────────────────────────────────────
def gh(method, path, body=None):
    hdr = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28",
           "User-Agent": "perfume-watcher"}
    tok = os.getenv("GITHUB_TOKEN", "")
    if tok:
        hdr["Authorization"] = f"Bearer {tok}"
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(f"{GH_API}{path}", data=data, method=method, headers=hdr)
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except Exception as e:
        return 0, type(e).__name__


def queue_next():
    """Make sure another run of this workflow is waiting to start when this one ends."""
    if not (CHAIN and REPO):
        return None
    code, body = gh("GET", f"/repos/{REPO}/actions/workflows/{WF}/runs?per_page=10")
    if code == 200:
        try:
            runs = json.loads(body).get("workflow_runs") or []
        except ValueError:
            runs = []
        if any(str(r.get("id")) != RUN_ID and r.get("status") in ("queued", "pending", "waiting", "requested")
               for r in runs):
            log("the next run is already waiting")
            return True
    code, _ = gh("POST", f"/repos/{REPO}/actions/workflows/{WF}/dispatches", {"ref": "main"})
    log("queued the next run" if code == 204 else f"couldn't queue the next run (HTTP {code})")
    return code == 204


# ── Telegram ─────────────────────────────────────────────────────────────────
def _key():
    return hashlib.sha256(("perfume-chat:" + TOKEN).encode()).digest()


def seal(chat):
    k, b = _key(), f"c:{chat}".encode()
    return bytes(x ^ k[i % len(k)] for i, x in enumerate(b)).hex()


def unseal(h):
    try:
        k, b = _key(), bytes.fromhex(h or "")
        s = bytes(x ^ k[i % len(k)] for i, x in enumerate(b)).decode()
    except (ValueError, UnicodeDecodeError):
        return None
    return s[2:] if s.startswith("c:") and re.fullmatch(r"-?\d+", s[2:]) else None


def tg(token, method, params):
    data = urllib.parse.urlencode(params).encode()
    req = urllib.request.Request(f"{TG}/bot{token}/{method}", data=data)
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            return json.loads(e.read().decode("utf-8"))
        except ValueError:
            return {"ok": False, "error_code": e.code}
    except Exception as e:
        return {"ok": False, "error_code": 0, "description": type(e).__name__}


def linked_chat(st):
    """Your chat with the perfume bot, from your /start (only ever the perfume bot's updates)."""
    res = tg(TOKEN, "getUpdates", {"timeout": 0, "allowed_updates": '["message"]'})
    if not res.get("ok"):
        return None, res.get("error_code")
    want = HW_CHAT if re.fullmatch(r"\d+", HW_CHAT) else None
    for u in res.get("result", []):
        m = u.get("message") or {}
        chat, who = m.get("chat") or {}, m.get("from") or {}
        if chat.get("type") == "private" and (want is None or str(who.get("id")) == want):
            st["chat"] = seal(chat["id"])
            return str(chat["id"]), None
    return None, None


def tag():
    return hashlib.sha256(TOKEN.encode()).hexdigest()[:12]


def shaky(r):
    return r.get("error_code") in (0, 429) or (r.get("error_code") or 0) >= 500


def resolve(st):
    if TOKEN:
        st["why"] = "start"
        cands = [c for c in (CHAT, unseal(st.get("chat")), HW_CHAT if re.fullmatch(r"\d+", HW_CHAT) else "") if c]
        hiccup, r = None, {}
        for c in dict.fromkeys(cands):
            for wait in (0, 2, 5):            # retry hiccups before switching bots
                if wait:
                    time.sleep(wait)
                r = tg(TOKEN, "getChat", {"chat_id": c})
                if r.get("ok") or not shaky(r):
                    break
            if r.get("ok"):
                st["good"] = seal(c)
                return TOKEN, c, True
            if r.get("error_code") == 401:
                st["why"] = "token"
                break
            if shaky(r):
                hiccup = hiccup or r
        else:
            c, err = linked_chat(st)
            if c:
                st["good"] = seal(c)
                return TOKEN, c, True
            good = unseal(st.get("good")) or (cands[0] if cands and st.get("hello") == tag() else None)
            if hiccup and good:
                st["why"] = "net"
                log(f"couldn't check the perfume bot ({hiccup.get('error_code')}: "
                    f"{str(hiccup.get('description', ''))[:60]}); sending with it anyway")
                return TOKEN, good, True
            if hiccup:
                st["why"] = "net"
        r = hiccup or r
        log(f"the perfume bot can't reach you yet ({r.get('error_code')}: "
            f"{str(r.get('description', ''))[:60]}); using the Hot Wheels bot")
    return HW_TOKEN, HW_CHAT, False


def raw_send(token, chat, text, preview):
    if not token or not chat:
        log("no Telegram bot to send with: " + text.replace("\n", " | ")[:200])
        return False
    for attempt in range(3):
        wait = _last_send[0] + SEND_GAP - time.time()
        if wait > 0:
            time.sleep(wait)
        r = tg(token, "sendMessage", {"chat_id": chat, "text": text[:4000],
                                      "disable_web_page_preview": "false" if preview else "true"})
        _last_send[0] = time.time()
        retry = (r.get("parameters") or {}).get("retry_after")
        if r.get("ok") or attempt == 2:
            break
        if r.get("error_code") == 429 and isinstance(retry, int) and retry <= 30:
            time.sleep(retry)
        elif shaky(r) and r.get("error_code") != 429:
            time.sleep(3)                     # network blip
        else:
            break
    _last_err[0] = None if r.get("ok") else r.get("error_code")
    if r.get("ok"):
        _last_msg[0] = (token, chat, (r.get("result") or {}).get("message_id"))
    else:
        log(f"Telegram refused a message ({r.get('error_code')}: {r.get('description', '')[:80]})")
    return bool(r.get("ok"))


def ensure_dest(st):
    if not _dest or (not _dest[0][2] and st.get("why") == "net" and time.time() - _dest_at[0] >= 300):
        _dest[:] = [resolve(st)]              # recheck 5 min after a hiccup
        _dest_at[0] = time.time()
    return _dest[0]


def send(st, text, preview=False):
    token, chat, mine = ensure_dest(st)
    if raw_send(token, chat, text, preview):
        return True
    if mine:
        if _last_err[0] in (400, 401, 403):
            _dest[0] = (HW_TOKEN, HW_CHAT, False)
        return raw_send(HW_TOKEN, HW_CHAT, text, preview)
    return False


def edit(msg, text):
    token, chat, mid = msg
    for _ in range(2):
        r = tg(token, "editMessageText", {"chat_id": chat, "message_id": mid, "text": text[:4000],
                                          "disable_web_page_preview": "false"})
        wait = (r.get("parameters") or {}).get("retry_after")
        if r.get("ok") or not isinstance(wait, int) or wait > 30:
            break
        time.sleep(wait)
    return bool(r.get("ok"))


def summary(st, ids):
    by = {w["store"]: [] for w in WATCHES}         # stores in their usual order
    for w in WATCHES:
        if w["id"] in ids:
            by[w["store"]].append(w)
    out = []
    for store, ws in by.items():
        if not ws:
            continue
        parts = []
        for w in ws:
            s = wstate(st, w)
            n_in = sum(1 for it in s["items"].values() if it.get("a"))
            n = (f"{n_in} in stock" if not parts else str(n_in)) if n_in else "none right now"
            n = (w.get("about") or n) if s.get("learnt") else "can't read it yet"
            parts.append(f"{w['label']} ({n})")
        out.append(f"• {store}: " + ", ".join(parts))
    return out


def greet(st):
    """The first message, a 'Connected' when the perfume bot starts working, a note when
    more stores are added — and a reminder now and then if the perfume bot can't reach you."""
    token, chat, mine = ensure_dest(st)
    ids = [w["id"] for w in WATCHES]
    hello = tag() if mine else "hw"
    tail = ("I'll message you the moment something new is listed or comes back in stock, "
            "and when one of these stores starts a new sale.")
    later = [] if mine or TOKEN else ["(Alerts come here until your perfume bot is set up.)"]
    added = [i for i in ids if i not in (st.get("cover") or ["whiff-partials"])]
    if mine and st.get("hello") != hello:
        text = ["✅ Connected. Perfume alerts will come here."] + summary(st, ids) + [tail]
    elif not mine and not st.get("hello"):
        text = ["🧴 Perfume watcher is on."] + summary(st, ids) + [tail] + later
    elif added:
        text = ["🧴 Perfume watcher now also covers:"] + summary(st, added) + [tail] + later
    else:
        if (not mine and TOKEN and st.get("why") in ("start", "token")
                and time.time() - st.get("nudge", 0) >= NUDGE_EVERY):
            st["nudge"] = time.time()
            why = ("Telegram didn't accept the PERFUME_BOT_TOKEN secret; copy the token from @BotFather again"
                   if st.get("why") == "token" else "Open it in Telegram and tap Start")
            raw_send(token, chat, f"🧴 Your perfume bot can't message you yet. {why} "
                                  "(perfume alerts come here until then).", False)
        return
    if raw_send(token, chat, "\n".join(text), False):
        st["hello"], st["cover"] = hello, ids


def failed(st, w, now, why):
    """A warning once a list has failed for a while: 2 hours, or 3 hours when the store is
    only saying 'too many requests'. Shorter outages pass by themselves and aren't worth one."""
    ws = wstate(st, w)
    if not ws.get("fail_since"):
        ws["fail_since"] = now
    limit = REFUSED_WARN if why in REFUSED else FAIL_WARN
    if ws.get("fail_warned") or now - ws["fail_since"] < limit:
        return
    group = [x for x in WATCHES if x["store"] == w["store"] and wstate(st, x).get("fail_since")
             and not wstate(st, x).get("fail_warned") and now - wstate(st, x)["fail_since"] >= limit - 60]
    for x in group:
        wstate(st, x)["fail_warned"] = True
    since = hm(min(wstate(st, x)["fail_since"] for x in group))
    what = ", ".join(x["label"] for x in group)
    whose = w["store"] + ("'" if w["store"].endswith("s") else "'s")
    if why in ("URLError", "TimeoutError", "timeout", "ConnectionResetError", "RemoteDisconnected",
               "IncompleteRead", "ConnectionRefusedError", "SSLError"):
        why = "its site isn't responding"
    elif why.startswith("HTTP 5"):
        why = f"its site is having trouble, {why}"
    elif why in ("not the usual product list", "unexpected data"):
        why = "its pages look different, so the watcher may need an update"
    if why == "HTTP 404":
        note("warn", f"{whose} {what} page has gone (404) since {since}")
    elif why in REFUSED:
        note("warn", f"{w['store']} has been refusing the watcher since {since} ({why}, too many requests), "
                     f"so its {what} alerts are paused")
    else:
        note("warn", f"I can't read {whose} {what} since {since} ({why})")


def recovered(st, w):
    if not wstate(st, w).get("fail_warned"):
        wstate(st, w)["fail_since"] = None
        return
    for x in WATCHES:
        if x["store"] == w["store"]:
            wstate(st, x)["fail_since"], wstate(st, x)["fail_warned"] = None, False
    note("ok", w["store"])


def note(kind, text):
    _outbox.append((time.time(), kind, text))


def flush(st, force=False):
    """Warnings and all-clears go out a few seconds late, gathered into one message each."""
    if not _outbox or (not force and time.time() - _outbox[0][0] < NOTE_WAIT):
        return
    warns = [t for _, k, t in _outbox if k == "warn"]
    oks = list(dict.fromkeys(t for _, k, t in _outbox if k == "ok"))
    _outbox.clear()
    if len(warns) == 1:
        send(st, f"⚠️ {warns[0]}. I'll keep trying.")
    elif warns:
        send(st, "⚠️ I'll keep trying, but for now:\n• " + "\n• ".join(warns))
    if oks:
        names = oks[0] if len(oks) == 1 else ", ".join(oks[:-1]) + " and " + oks[-1]
        send(st, f"✅ {names} can be read again.")


# off by default: >0 hands over once this many stores refuse together (a blocked runner address)
IP_BLOCK = int(os.getenv("PERFUME_IP_BLOCK_SITES", "0"))
IP_BLOCK_SHADOW = 3
_ip_shadow = [False]


def refused_by(refused, sites):
    """Who is refusing this runner, when that's worth a fresh run; else None."""
    for x in WATCHES:
        if x["id"] in FAST and max(refused.get(x["site"], 0), _live_refused.get(x["id"], 0)) >= 2:
            return f"{x['store']}'s {x['label']} are"
    if sites and all(refused.get(s, 0) >= 2 for s, _ in sites):
        return "every store is"
    n = sum(1 for s, _ in sites if refused.get(s, 0) >= 2)
    fast_hit = any(x["id"] in FAST and max(refused.get(x["site"], 0), _live_refused.get(x["id"], 0)) >= 1
                   for x in WATCHES)
    if fast_hit and IP_BLOCK and n >= IP_BLOCK:
        return f"{n} stores are"
    if fast_hit and not IP_BLOCK and n >= IP_BLOCK_SHADOW and not _ip_shadow[0]:
        _ip_shadow[0] = True
        log(f"shadow: {n} stores refusing this runner at once; the early hand-over would go now")
    return None


def handoff_ok(st, now):
    """At most three early hand-overs in half an hour, so a wider block can't make runs churn."""
    st["handoffs"] = [t for t in st.get("handoffs", []) if now - t < HANDOFF_WINDOW]
    return len(st["handoffs"]) < HANDOFF_MAX


# off by default: 1 stops handing over for half an hour once a fresh runner is refused at once too
HANDOFF_DUD = os.getenv("PERFUME_HANDOFF_DUD", "0") == "1"
_dud_said = [False]


def stay_on(st, now, t0):
    """True when a hand-over is pointless: the store refuses fresh runners too (31 Dec: 48 of 48)."""
    last = max(st.get("handoffs") or [0])
    if 0 <= t0 - last < 120 and now - t0 < 120:     # this run is the fresh one and is refused already
        st["handoff_dud"] = int(now)
    if now - st.get("handoff_dud", 0) >= HANDOFF_WINDOW:
        return False
    if not _dud_said[0]:
        _dud_said[0] = True
        log(("" if HANDOFF_DUD else "shadow: ") + "a fresh runner was refused at once too, so it's the store, "
            "not this runner; " + ("staying on" if HANDOFF_DUD else "would stay on instead of handing over"))
    return HANDOFF_DUD


def flexy_job(w, kind, p, vs, v, msg):
    t0 = time.time()
    try:
        url, got = flexy_link(w, p, v)
    except Exception as e:
        url, got = None, type(e).__name__
    took = time.time() - t0
    if url:
        price = num(v.get("price"))
        did, why = "FlexyPe link works", rupees(got)
        if got != price:
            why += f", alert said {rupees(price)}"
        if FLEXY:
            ok = bool(msg and msg[2]) and edit(msg, alert_text(w, kind, p, vs, url))
            did = "FlexyPe link added" if ok else "FlexyPe link made but not added"
    else:
        did, why = "no FlexyPe link", got
    log(f"{w['id']}: {'' if FLEXY else 'shadow: '}{did} ({took:.1f} s, {why}): {p['title'].strip()}")


def flexy_later(w, kind, p, vs, msg):
    """Runs beside the watcher once the alert is out, so it can't hold an alert up."""
    v = one_bottle(w, p, vs)
    if (FLEXY or FLEXY_SHADOW) and v and w.get("live") and time.time() >= _link_rest[0]:
        threading.Thread(target=flexy_job, args=(w, kind, p, vs, v, msg), name="flexy", daemon=True).start()


def _per_watch(name, default):
    return {k: float(v) for k, _, v in (x.partition("=") for x in re.split(r"[\s,;]+", os.getenv(name, default)) if "=" in x)}


# off by default: watch=seconds folds that list's new items into one message per window
DIGEST = _per_watch("PERFUME_NEW_DIGEST", "")
DIGEST_SHADOW = _per_watch("PERFUME_NEW_DIGEST_SHADOW", "sillage-decants=900")   # only logs


def slim(p, vs):
    keep = ("id", "title", "price", "compare_at_price", "available")
    return ({k: p[k] for k in ("id", "title", "handle", "url", "scent") if k in p},
            [{k: v[k] for k in keep if k in v} for v in vs])


def digest_hold(st, w, keep, now):
    """New items of a digest list wait for the window; the shadow only logs what it would hold."""
    new = [e for e in keep if e[0] == "new"]
    if not new:
        return keep
    wid = w["id"]
    if DIGEST.get(wid):
        d = st.setdefault("digest", {}).setdefault(wid, {"t": now, "ev": []})
        d["ev"] += [["new", k, *slim(p, vs)] for _, k, p, vs in new]
        return [e for e in keep if e[0] != "new"]
    if DIGEST_SHADOW.get(wid):
        d = st.setdefault("digest_shadow", {}).get(wid)
        if not d or now - d["t"] >= DIGEST_SHADOW[wid]:
            d = st["digest_shadow"][wid] = {"t": now, "n": 0}
        d["n"] += len(new)
        if d["n"] > len(new):
            log(f"shadow: {wid}: new-digest would fold this into one message ({d['n']} new in "
                f"{int(DIGEST_SHADOW[wid] // 60)} min): {new[0][2]['title'].strip()}")
    return keep


def digest_flush(st, now, force=False):
    """Sends each digest whose window is over. True when something was sent."""
    out = False
    for wid, d in list((st.get("digest") or {}).items()):
        win = DIGEST.get(wid)
        if win and now - d["t"] < win and not force:
            continue
        del st["digest"][wid]
        w = next((x for x in WATCHES if x["id"] == wid), None)
        ev = [tuple(e) for e in d["ev"]]
        if w is None or not ev:
            continue
        send(st, bulk_text(w, ev) if len(ev) > 1 else alert_text(w, *ev[0][:1], *ev[0][2:]), preview=len(ev) == 1)
        out = True
    return out


def deliver(st, w, ev, now):
    """Send one watch's news: one message each, or one list when there are many. An item
    another list already announced in the last few hours isn't announced twice."""
    sent = st.setdefault("sent", {})
    keep = []
    for e in ev:
        dk = f"{host(w['site'])}|{e[1]}"
        prev = sent.get(dk)
        if prev and prev[1] != w["id"] and now - prev[0] < XGUARD:
            log(f"{w['id']}: {e[2]['title']} — already announced via {prev[1]}")
            continue
        sent[dk] = [now, w["id"]]
        keep.append(e)
    for kind, _, p, _ in keep:
        log(f"{w['id']}: {kind}: {p['title']}")
    keep = digest_hold(st, w, keep, now)
    if len(keep) > BULK:
        send(st, bulk_text(w, keep))
    else:
        for kind, _, p, vs in keep:
            _last_msg[0] = None
            send(st, alert_text(w, kind, p, vs), preview=True)
            flexy_later(w, kind, p, vs, _last_msg[0])
    for k in [k for k, (t, _) in sent.items() if now - t > max(XGUARD, 86400)]:
        del sent[k]
    return bool(keep)


def handle(st, w, ev, why, now, pause, refused):
    """After one read: a warning when it keeps failing, a pause when the store refuses
    us, and the alerts. True when something was sent."""
    if ev is None:
        log(f"{w['id']}: read failed: {why}")
        failed(st, w, now, why)
        if why in REFUSED:
            refused[w["site"]] = refused.get(w["site"], 0) + 1
            pause[w["site"]] = time.time() + (BACKOFF_FIRST if refused[w["site"]] == 1 else BACKOFF)
        return False
    refused.pop(w["site"], None)
    recovered(st, w)
    return deliver(st, w, ev, now) if ev else False


def fetch_safe(w):
    try:
        return fetch(w)
    except Exception as e:
        return None, f"unexpected data ({type(e).__name__})"


def fast_lane(st, run, shared):
    """The FAST lists, read on their own: every `every` seconds, every BURST_EVERY
    for BURST_FOR after news."""
    fast = [w for w in WATCHES if w["id"] in FAST]
    nxt = {w["id"]: 0.0 for w in fast}
    burst = {}
    while not shared["stop"].is_set():
        now = time.time()
        w = None
        if _can_push[0]:
            w = next((w for w in fast if now >= nxt[w["id"]] and now >= shared["pause"].get(w["site"], 0)), None)
        if w is None:
            shared["stop"].wait(0.1)
            continue
        got = fetch_safe(w)
        with LOCK:
            now = time.time()
            try:
                ev, why = check(st, w, now, got)
            except Exception as e:
                ev, why = None, "unexpected data"
                log(f"{w['id']}: error {e!r}")
            if handle(st, w, ev, why, now, shared["pause"], shared["refused"]):
                shared["urgent"] = True
                shared["news_at"] = now
                burst[w["id"]] = now + BURST_FOR
            shared["tried"].add(w["id"])
            run["checks"] += 1
            run["to"] = int(time.time())
            save(st)
        gap = BURST_EVERY if burst.get(w["id"], 0) > time.time() else w["every"]
        nxt[w["id"]] = time.time() + gap
        p = shared["pause"].get(w["site"], 0)
        if p > time.time():
            nxt[w["id"]] = min(nxt[w["id"]], p)


def sale_like(site, h, t):
    watched = {w["coll"] for w in WATCHES if w["site"] == site}
    return h not in watched and not SALE_SKIP.search(h) and bool(SALE_RE.search(h.replace("-", " ") + " " + t))


def shopify_sales(site):
    cs = []
    for page in range(1, 4):
        try:
            code, body = get(f"{site}/collections.json?limit=250&page={page}&_={int(time.time() * 1000)}")
            got = json.loads(body).get("collections") if code == 200 else None
        except Exception:
            got = None
        if not isinstance(got, list):
            return None
        cs += [c for c in got if isinstance(c, dict)]
        if len(got) < 250:
            break
    cur = {}
    for c in cs:
        h, t, n = c.get("handle"), str(c.get("title") or ""), c.get("products_count")
        if isinstance(h, str) and isinstance(n, int) and sale_like(site, h, t):
            cur[h] = (n, t.strip() or h)
    return cur


def next_sales(site):
    """Sale links in the site's menu, with how many products each page has."""
    try:
        code, body = get(f"{site}/api/menu")
        links = json.loads(body).get("links") if code == 200 else None
    except Exception:
        links = None
    if not isinstance(links, list):
        return None
    cur = {}
    for x in links:
        m = re.fullmatch(r"/collections/([\w-]+)", str(x.get("href") or "")) if isinstance(x, dict) else None
        t = str(x.get("label") or "").strip() if m else ""
        if m and sale_like(site, m.group(1), t):
            prods, _ = fetch_next({"id": f"sale:{m.group(1)}", "site": site, "coll": m.group(1), "page": site})
            if prods is None:
                return None
            cur[m.group(1)] = (len(prods), t or m.group(1))
    return cur


def check_sales(st, site, store, now, kind="shopify"):
    """A note when the store starts a sale: a sale-like collection that's new or no longer empty."""
    cur = next_sales(site) if kind == "next" else shopify_sales(site)
    if cur is None:
        return False
    sales = st.setdefault("sales", {})
    known = sales.get(host(site))
    sales[host(site)] = {h: n for h, (n, _) in cur.items()}
    if known is None:
        return False
    new = [(h, n, t) for h, (n, t) in cur.items() if n > 0 and known.get(h, 0) == 0]
    if not new:
        return False
    log(f"{store}: new sale {[h for h, _, _ in new]}")
    rows = [f"• {t} — {n} item{'s' if n != 1 else ''}\n  {site}/collections/{h}" for h, n, t in new[:8]]
    send(st, f"🏷️ NEW SALE{'S' if len(new) > 1 else ''} · {store}\n" + "\n".join(rows))
    return True


# ── the run ──────────────────────────────────────────────────────────────────
def runner_address():
    if not IP_URL:
        return
    try:
        with urllib.request.urlopen(IP_URL, timeout=5) as r:
            log(f"runner address {r.read().decode('ascii', 'replace').strip()[:45]}")
    except Exception as e:
        log(f"runner address unknown ({type(e).__name__})")


def _bye(*_):
    raise SystemExit(0)


def running(t0, shared):
    # past MAX_RUN only while the fast lane had news lately
    now = time.time()
    if now - t0 < MAX_RUN:
        return True
    ago = now - shared.get("news_at", 0)
    if ago >= STAY_NEWS:
        return False
    if not STAY:
        if not shared.get("stay_said"):
            shared["stay_said"] = True
            log(f"shadow: news {ago:.0f} s ago at the end of the run; would stay on")
        return False
    if now - t0 < MAX_RUN + STAY:
        if not shared.get("stay_said"):
            shared["stay_said"] = True
            log(f"news {ago:.0f} s ago; staying on")
        return True
    return False


def main():
    signal.signal(signal.SIGTERM, _bye)
    for f in (STOP, DONE):
        if os.path.exists(f):
            os.remove(f)
    _can_push[0] = pull()
    st = load()
    runner_address()
    queue_next()
    t0 = time.time()
    run = {"no": os.getenv("GITHUB_RUN_NUMBER", ""), "checks": 0, "from": int(t0)}
    due = {w["id"]: t0 for w in WATCHES}
    kinds = {w["site"]: w.get("kind", "shopify") for w in WATCHES}
    sites = list(dict.fromkeys((w["site"], w["store"]) for w in WATCHES if kinds[w["site"]] in ("shopify", "next")))
    sales_due = {s: t0 + SALES_FIRST for s, _ in sites}
    pause, tried, refused = {}, set(), {}
    greeted = queued = handed = False
    last_push = next_pull = t0
    shared = {"stop": threading.Event(), "pause": pause, "refused": refused, "tried": tried, "urgent": False}
    lane = None
    if any(w["id"] in FAST for w in WATCHES):
        lane = threading.Thread(target=fast_lane, args=(st, run, shared), daemon=True)
        lane.start()
    try:
        while not os.path.exists(STOP) and running(t0, shared):
            now = time.time()
            if not _can_push[0]:               # no memory, no alerts: an empty one would repeat old news later
                if now >= next_pull:
                    next_pull = now + PULL_RETRY
                    if pull(tries=1):
                        with LOCK:
                            fresh = load()
                            st.clear()
                            st.update(fresh)
                        _can_push[0] = True
                        log("memory readable again; watching")
                if not _can_push[0]:
                    time.sleep(0.2)
                    continue
            w = next((w for w in WATCHES if w["id"] not in FAST and now >= due[w["id"]]
                      and now >= pause.get(w["site"], 0)), None)
            sale = next((s for s in sites if now >= sales_due[s[0]] and now >= pause.get(s[0], 0)), None)
            if w is None and sale is None:
                who = None if handed else refused_by(refused, sites)
                if who and handoff_ok(st, now) and not stay_on(st, now, t0):
                    handed = True
                    if queue_next():
                        st["handoffs"].append(int(now))
                        log(f"{who} refusing this runner (too many requests); handing over to a fresh run")
                        break
                time.sleep(0.2)
                continue
            urgent = False
            got = fetch_safe(w) if w is not None else None
            LOCK.acquire()
            try:
                now = time.time()
                if w is not None:
                    try:
                        ev, why = check(st, w, now, got)
                    except Exception as e:
                        ev, why = None, "unexpected data"
                        log(f"{w['id']}: error {e!r}")
                    urgent = handle(st, w, ev, why, now, pause, refused)
                    due[w["id"]] = time.time() + (max(w["every"], GONE_EVERY) if why == "HTTP 404" else w["every"])
                    if w["site"] in pause and pause[w["site"]] > time.time():
                        due[w["id"]] = min(due[w["id"]], pause[w["site"]])
                    tried.add(w["id"])
                    run["checks"] += 1
                else:
                    try:
                        urgent = check_sales(st, sale[0], sale[1], now, kinds[sale[0]])
                    except Exception as e:
                        log(f"{sale[1]}: sales check error {e!r}")
                    sales_due[sale[0]] = time.time() + SALES_EVERY
                who = None if handed else refused_by(refused, sites)
                if who and handoff_ok(st, now) and not stay_on(st, now, t0):
                    handed = True
                    if queue_next():
                        st["handoffs"].append(int(now))
                        log(f"{who} refusing this runner (too many requests); handing over to a fresh run")
                        break
                flush(st)
                urgent = digest_flush(st, time.time()) or urgent
                run["to"] = int(time.time())
                st["run"] = run
                if not greeted and len(tried) == len(WATCHES):
                    greeted = True
                    before = (st.get("hello"), st.get("cover"))
                    greet(st)
                    urgent = urgent or (st.get("hello"), st.get("cover")) != before
                save(st)
                if shared["urgent"]:
                    urgent, shared["urgent"] = True, False
            finally:
                LOCK.release()
            if urgent or time.time() - last_push >= PUSH_EVERY:
                push(st, "news" if urgent else "regular")
                last_push = time.time()
            if not queued and time.time() - t0 >= MAX_RUN - 120:
                queued = True
                queue_next()
    finally:
        shared["stop"].set()
        if lane is not None:
            lane.join(timeout=20)
        with LOCK:
            flush(st, force=True)
            st["run"] = run
            save(st)
        final_push(st)
        end = time.time() + 5
        for t in threading.enumerate():
            if t.name == "flexy":      # a link still being made
                t.join(timeout=max(0, end - time.time()))
        log(f"stopped after {run['checks']} checks")
        open(DONE, "w").close()


if __name__ == "__main__":
    main()
