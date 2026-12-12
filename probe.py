#!/usr/bin/env python3
"""Probe #112: acordell-partials has failed with URLError for 26 h. DNS, TLS, HTTP for acordell.com and www."""
import socket, ssl, time, urllib.request, urllib.error

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"


def log(*a):
    print(f"[{time.strftime('%H:%M:%S', time.gmtime(time.time() + 19800))} IST]", *a, flush=True)


for h in ["acordell.com", "www.acordell.com", "acordell.in", "www.acordell.in"]:
    try:
        log("dns", h, sorted({x[4][0] for x in socket.getaddrinfo(h, 443)}))
    except Exception as e:
        log("dns", h, "FAIL", repr(e))
for u in ["https://acordell.com/wp-json/wc/store/v1/products?per_page=5&search=decant",
          "https://www.acordell.com/wp-json/wc/store/v1/products?per_page=5&search=decant",
          "https://acordell.com/", "http://acordell.com/", "https://www.acordell.com/",
          "https://acordell.in/", "https://www.acordell.in/"]:
    try:
        req = urllib.request.Request(u, headers={"User-Agent": UA, "Accept": "*/*"})
        with urllib.request.urlopen(req, timeout=20) as r:
            b = r.read(400)
            log("get", u, r.status, r.geturl(), r.headers.get("Server"), b[:200])
    except urllib.error.HTTPError as e:
        log("get", u, "HTTP", e.code, e.headers.get("Server"))
    except Exception as e:
        log("get", u, "FAIL", repr(e)[:300])
log("done")
