#!/usr/bin/env python3
"""Check CoreMarkets data. Usage: verify.py [--readings reports/readings.json]
Compares the CSV files with an independent second reading of the publishers' figures,
then checks sums, dates and growth. Writes reports/latest.json. Exit code 1 = do not publish."""
import csv, json, sys, datetime, pathlib
R = pathlib.Path(__file__).resolve().parent.parent
rp = pathlib.Path(sys.argv[sys.argv.index("--readings") + 1]) if "--readings" in sys.argv else R / "reports/readings.json"
load = lambda n: list(csv.DictReader(open(R / "data" / f"{n}.csv", encoding="utf-8")))
q, p, lx, ie = (load(n) for n in ("quarters", "positions", "luxembourg", "ireland"))
checks = []
def ok(name, good, detail=""): checks.append({"check": name, "passed": bool(good), "detail": detail})
def near(a, b, tol): return abs(float(a) - float(b)) <= tol
G = ("retail", "spezial", "closed", "mandates")
D = datetime.date.fromisoformat

# 1 second reading
rd = json.load(open(rp, encoding="utf-8")) if rp.exists() else {}
key = {"quarters": "quarter", "positions": "key", "luxembourg": "period", "ireland": "period"}
need = {"quarters": [q[-1]["quarter"]], "positions": [r["key"] for r in p], "luxembourg": [lx[-1]["period"]], "ireland": [ie[-1]["period"], ie[-2]["period"]]}
must = {"quarters": [f"{m}_{k}" for m in ("assets", "sales") for k in G + ("total",)],
        "positions": ["assets", "assets_prev_quarter", "assets_prev_year", "sales_quarter", "sales_prev_quarter", "sales_quarter_prev_year", "sales_ytd", "sales_ytd_prev_year"],
        "luxembourg": ["net_assets_bn", "fund_units", "ucis", "change_12m_pct"], "ireland": ["total_eur_m", "ucits_eur_m", "funds_incl_subfunds"]}
n = 0
for t, rows in (("quarters", q), ("positions", p), ("luxembourg", lx), ("ireland", ie)):
    by = {r[key[t]]: r for r in rows}; bad = []
    for k in need[t]:
        miss = [c for c in must[t] if c not in rd.get(t, {}).get(k, {})]
        if miss: bad.append(f"{k}: not re-read: {', '.join(miss)}")
    for k, vals in rd.get(t, {}).items():
        for c, v in vals.items():
            n += 1
            if k not in by or by[k].get(c) in (None, "") or not near(by[k][c], v, 0.0501 if t in ("quarters", "positions") else 1e-6):
                bad.append(f"{k} {c}: file {by.get(k, {}).get(c)}, source {v}")
    ok(f"Second reading agrees: {t}", not bad, "; ".join(bad[:12]))
# 2 sums
bad = [f"{r['quarter']} {m}" for r in q for m in ("assets", "sales") if not near(sum(float(r[f"{m}_{k}"]) for k in G), r[f"{m}_total"], .5)]
ok("Germany: segments add up to the total in every quarter", not bad, ", ".join(bad))
P = {r["key"]: r for r in p}; cols = must["positions"]; cat = [r for r in p if r["kind"] == "category"]
bad = [c for c in cols if not near(sum(float(P[k][c]) for k in G), P["total"][c], .5)]
ok("Germany: segments add up in every comparison column", not bad, ", ".join(bad))
bad = [c for c in cols if not near(sum(float(r[c]) for r in cat), P["retail"][c], 1)]
ok("Germany: 11 fund types add up to retail funds", len(cat) == 11 and not bad, ", ".join(bad) or f"{len(cat)} types")
# 3 files agree, dates
Q = {r["period_end"]: r for r in q}; as_of = p[0]["as_of"]; py = f"{int(as_of[:4]) - 1}{as_of[4:]}"
bad = [f"{k} {c}" for k in G + ("total",) for c, r, m in (("assets", q[-1], "assets"), ("sales_quarter", q[-1], "sales"), ("assets_prev_quarter", q[-2], "assets"), ("sales_prev_quarter", q[-2], "sales"), ("assets_prev_year", Q.get(py), "assets"), ("sales_quarter_prev_year", Q.get(py), "sales")) if r is None or not near(P[k][c], r[f"{m}_{k}"], .11)]
ok("Germany: both files show the same latest, previous and last-year figures", q[-1]["period_end"] == as_of and not bad, ", ".join(bad))
def gaps(rows): return [(D(b["period_end"]).year - D(a["period_end"]).year) * 12 + D(b["period_end"]).month - D(a["period_end"]).month for a, b in zip(rows, rows[1:])]
ok("Germany: quarters follow each other without gaps", set(gaps(q)) == {3})
ok("Luxembourg: dates are in order without gaps", set(gaps(lx)[:-1]) == {3} and gaps(lx)[-1] in (1, 2, 3))
ok("Ireland: dates are in order without gaps", set(gaps(ie)[:-1]) == {12} and 1 <= gaps(ie)[-1] <= 12)
today = datetime.date.today()
ok("No figures dated in the future", all(D(r["period_end"]) <= today for r in q + lx + ie) and D(as_of) <= today)
# 4 growth and plausibility
l = lx[-1]; prev = next((r for r in lx if r["period_end"][:7] == f"{int(l['period_end'][:4]) - 1}{l['period_end'][4:7]}"), None)
pub = rd.get("luxembourg_last_year_bn")
base = float(prev["net_assets_bn"]) if prev else pub
ok("Luxembourg: 12-month growth matches the CSSF's published figure", base and l["change_12m_pct"] and near((float(l["net_assets_bn"]) / base - 1) * 100, l["change_12m_pct"], .02), f"computed {(float(l['net_assets_bn']) / base - 1) * 100:.2f}%, published {l['change_12m_pct']}%" if base else "no last-year figure")
g = rd.get("ireland_published_growth_pct", {})
for c, nm in (("total_eur_m", "total"), ("ucits_eur_m", "ucits")):
    calc = (float(ie[-1][c]) / float(ie[-2][c]) - 1) * 100
    ok(f"Ireland: {nm} growth matches the published figure", nm in g and near(calc, g[nm], .6), f"computed {calc:.1f}%, published {g.get(nm)}%")
ok("Ireland: UCITS are smaller than the total", all(float(r["ucits_eur_m"]) < float(r["total_eur_m"]) for r in ie))
jumps = [f"{nm} {r[k]}" for nm, rows, c, k, lim in (("Germany", q, "assets_total", "quarter", .15), ("Luxembourg", lx, "net_assets_bn", "period", .15), ("Ireland", ie, "total_eur_m", "period", .35)) for a, r in zip(rows, rows[1:]) if abs(float(r[c]) / float(a[c]) - 1) > lim]
ok("No implausible jumps in net assets", not jumps, ", ".join(jumps))

good = all(c["passed"] for c in checks)
out = {"verified": good, "checked_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "values_compared_with_source": n,
       "data_as_of": {"germany": as_of, "luxembourg": lx[-1]["period_end"], "ireland": ie[-1]["period_end"]}, "sources": rd.get("sources", []), "checks": checks}
json.dump(out, open(R / "reports/latest.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
for c in checks: print("PASS" if c["passed"] else "FAIL", c["check"], ("| " + c["detail"]) if c["detail"] else "")
print("\nVERIFIED" if good else "\nNOT VERIFIED: do not publish", f"({n} values compared with the source)")
sys.exit(0 if good else 1)
