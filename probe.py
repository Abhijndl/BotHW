import json, urllib.request
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36", "Accept": "application/json"}
B = "https://0dzeak-1m.myshopify.com"
for c in ["partial-sale", "testers", "flash-sale"]:
    ps = []
    for page in range(1, 6):
        d = json.loads(urllib.request.urlopen(urllib.request.Request(f"{B}/collections/{c}/products.json?limit=250&page={page}", headers=UA), timeout=40).read())
        ps += d.get("products") or []
        if len(d.get("products") or []) < 250: break
    av = [p for p in ps if any(v.get("available") for v in p.get("variants") or [])]
    print(c, "total", len(ps), "available", len(av))
    if c == "partial-sale":
        for p in sorted(ps, key=lambda p: p.get("published_at") or "", reverse=True)[:12]:
            print("  ", p["title"][:50], any(v.get("available") for v in p["variants"]), p.get("published_at"), p.get("updated_at"))
