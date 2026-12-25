#!/usr/bin/env python3
"""Check data/regulation.json and data/news.json before publishing. Exit code 1 = do not publish."""
import json, sys, datetime, pathlib
from urllib.parse import urlparse
R = pathlib.Path(__file__).resolve().parent.parent
OFFICIAL = ("bafin.de", "bundesbank.de", "bundesfinanzministerium.de", "bgbl.de", "recht.bund.de", "cssf.lu", "legilux.public.lu", "centralbank.ie", "irishstatutebook.ie", "gov.ie", "europa.eu")
bad = []; D = datetime.date.fromisoformat; today = datetime.date.today()
reg, news = (json.load(open(R / "data" / f"{n}.json", encoding="utf-8")) for n in ("regulation", "news"))
def host(u):
    p = urlparse(u); return p.hostname or "" if p.scheme == "https" else ""
ids = [r["id"] for r in reg["items"] + news["items"]]
if len(ids) != len(set(ids)): bad.append("duplicate ids")
for r in reg["items"]:
    for k in ("id", "country", "date", "when", "title", "affects", "action", "status", "source", "url", "official"):
        if r.get(k) in (None, "", []): bad.append(f"{r.get('id')}: {k} missing")
    D(r["date"])
    if not set(r["country"]) <= {"DE", "LU", "IE", "EU"}: bad.append(f"{r['id']}: unknown country")
    h = host(r["url"]); off = any(h == o or h.endswith("." + o) for o in OFFICIAL)
    if not h: bad.append(f"{r['id']}: link is not https")
    if bool(r["official"]) != off: bad.append(f"{r['id']}: marked official={r['official']} but the link is {h}")
    if r["when"][0].isdigit() and datetime.datetime.strptime(r["when"], "%d %b %Y").date() != D(r["date"]): bad.append(f"{r['id']}: date and label differ")
for r in news["items"]:
    for k in ("id", "country", "date", "company", "title", "summary", "source", "url"):
        if not r.get(k): bad.append(f"{r.get('id')}: {k} missing")
    if r["country"] not in ("DE", "LU", "IE"): bad.append(f"{r['id']}: unknown country")
    if not host(r["url"]): bad.append(f"{r['id']}: link is not https")
    if not today - datetime.timedelta(days=100) <= D(r["date"]) <= today: bad.append(f"{r['id']}: date outside the last 100 days")
    if len(r["summary"]) > 180: bad.append(f"{r['id']}: summary too long")
print("\n".join(bad) if bad else f"FEED OK: {len(reg['items'])} regulation entries ({sum(r['official'] for r in reg['items'])} official), {len(news['items'])} launches")
sys.exit(bool(bad))
