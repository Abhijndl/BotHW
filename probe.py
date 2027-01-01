import os, time
# the backup reader itself: would every alert read the same as from the usual list
os.environ.update(PERFUME_STATE_BRANCH="", PERFUME_API_BACKUP="1")
import perfume_new as P
print(time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()), "| backup on:", P.API_BACKUP)
for wid in ("whiff-partials", "whiff-flash", "whiff-testers"):
    w = next(x for x in P.WATCHES if x["id"] == wid)
    t = time.time()
    a, why_a = P.fetch_live(w)
    t1 = time.time()
    b, why_b = P.fetch_api(w)
    t2 = time.time()
    if a is None or b is None:
        print(wid, "list:", why_a or "fine", "| API:", why_b or "fine")
        continue
    A, B = P.rows_of(w, a), P.rows_of(w, b)
    both = A.keys() & B.keys()
    text = [k for k in both if any(P.alert_text(w, kind, *A[k]) != P.alert_text(w, kind, *B[k]) for kind in ("new", "back"))]
    stock = [k for k in both if P.available(A[k][1]) != P.available(B[k][1])]
    notes = sum(bool(P.accords(p)) for p, _ in A.values()), sum(bool(P.accords(p)) for p, _ in B.values())
    print(f"{wid}: list {len(A)} in {t1 - t:.2f} s, API {len(B)} in {t2 - t1:.2f} s | only in one {len(A.keys() ^ B.keys())} | stock differs {len(stock)} | alert text differs {len(text)} | with scent notes {notes}")
    for k in text[:3]:
        print("   list:", P.alert_text(w, "back", *A[k]).replace("\n", " | ")[:330])
        print("   API :", P.alert_text(w, "back", *B[k]).replace("\n", " | ")[:330])
    time.sleep(1)
w = next(x for x in P.WATCHES if x["id"] == "whiff-partials")
P._live_rest[w["id"]] = time.time() + 30          # as after a refusal
got, why = P.fetch(w)
print("as after a refusal:", why or f"{len(got)} partials, {sum(P.available(p['variants']) for p in got)} in stock", "| counts toward a hand-over:", bool(P._live_refused))
print(time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()))
