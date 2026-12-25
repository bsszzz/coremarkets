#!/usr/bin/env python3
"""Build index.html and archive.html, check the rendered numbers, take screenshots.
Refuses to run unless reports/latest.json says the current data is verified. Needs: pip install playwright (Chromium)."""
import csv, hashlib, json, subprocess, re, sys, shutil, threading, functools, http.server, pathlib, datetime, html, glob
from playwright.sync_api import sync_playwright
R = pathlib.Path(__file__).resolve().parent.parent
rep = json.load(open(R / "reports/latest.json"))
if not rep["verified"]: sys.exit("Data is not verified. Run tools/verify.py first.")
day = datetime.date.fromisoformat(rep["checked_at"][:10]); nice = f"{day.day} {day:%B %Y}"
if subprocess.run([sys.executable, str(R / "tools/verify_feed.py")]).returncode: sys.exit("Feed is not valid.")
# remember when each regulation entry first appeared or last changed, so the page can mark it New or Changed
sf = R / "data/feed_seen.json"; first = not sf.exists(); seen = {} if first else json.load(open(sf)); led = {}
for r in json.load(open(R / "data/regulation.json"))["items"]:
    k = [r["date"], r["status"]]; e = seen.get(r["id"])
    if e is None: e = {"key": k} if first else {"key": k, "added": str(datetime.date.today())}
    elif e["key"] != k: e = {**e, "key": k, "changed": str(datetime.date.today())}
    led[r["id"]] = e
json.dump(led, open(sf, "w"), indent=1)
src = (R / "src/page.html").read_text(encoding="utf-8")
src = re.sub(r'<meta name="dash[^>]*>\n?|<link rel="stylesheet" href="fonts.css">\n?', "", src)
def one(a, b):
    global src
    assert src.count(a) == 1, a
    src = src.replace(a, b)
one('<p>Sources: ', f'<p>Figures checked against the publishers on {nice}, {rep["values_compared_with_source"]} values compared. <a href="reports/latest.json">Check report</a></p>\n <p>Sources: ')
ver = lambda f: f + '?v=' + hashlib.sha256((R / f).read_bytes()).hexdigest()[:10]  # new address whenever a file changes, so browsers never mix old and new files
head = lambda t: f'<!doctype html>\n<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex"><title>{t}</title><meta name="description" content="Fund markets in Germany, Luxembourg and Ireland, compared with last year"><link rel="icon" href="assets/icon.svg" type="image/svg+xml"><meta property="og:type" content="website"><meta property="og:title" content="CoreMarkets"><meta property="og:description" content="Fund markets and regulation in Germany, Luxembourg and Ireland"><meta property="og:url" content="https://bsszzz.github.io/coremarkets/"><meta property="og:image" content="https://bsszzz.github.io/coremarkets/assets/preview.png"><link rel="stylesheet" href="{ver("assets/fonts.css")}"><style>body{{margin:0}}html{{scroll-behavior:auto}}</style>'
(R / "index.html").write_text(head("CoreMarkets") + f'<script src="{ver("assets/d3.min.js")}"></script><script src="{ver("assets/runtime.js")}"></script></head><body><div id="dash-root">\n' + src + "\n</div></body></html>\n", encoding="utf-8")

class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(H, directory=str(R)))
threading.Thread(target=srv.serve_forever, daemon=True).start()
url = f"http://127.0.0.1:{srv.server_port}/index.html"
name = "_".join(rep["data_as_of"][k] for k in ("germany", "luxembourg", "ireland"))
name = f"{day}_DE-{rep['data_as_of']['germany'][:7]}_LU-{rep['data_as_of']['luxembourg'][:7]}_IE-{rep['data_as_of']['ireland'][:7]}"
load = lambda n: list(csv.DictReader(open(R / "data" / f"{n}.csv", encoding="utf-8")))
with sync_playwright() as p:
    try: b = p.chromium.launch()
    except Exception: b = p.chromium.launch(executable_path=shutil.which("google-chrome") or shutil.which("chromium"))
    errs = []
    for label, w in (("desktop", 1280), ("phone", 400)):
        g = b.new_page(viewport={"width": w, "height": 900}, device_scale_factor=1 if w > 500 else 2)
        g.on("pageerror", lambda e: errs.append(str(e))); g.goto(url); g.wait_for_selector("html[data-ready=ok]", timeout=15000)
        g.evaluate("document.fonts.ready")
        if g.evaluate("document.documentElement.scrollWidth") > w: errs.append(f"page wider than screen at {w}px")
        if label == "desktop":
            shown = [[c.replace("\u2212", "-").replace(",", "").replace("+", "").replace("%", "") for c in r.split("\t")] for r in g.inner_text("#overview tbody").strip().split("\n")]
            P = {r["key"]: r for r in load("positions")}; lx = load("luxembourg"); ie = load("ireland")
            now = [float(P["total"]["assets"]) / 1000, float(lx[-1]["net_assets_bn"]), float(ie[-1]["total_eur_m"]) / 1000]
            old = [float(P["total"]["assets_prev_year"]) / 1000, None, float(ie[-2]["total_eur_m"]) / 1000]
            gr = [(now[0] / old[0] - 1) * 100, float(lx[-1]["change_12m_pct"]), (now[2] / old[2] - 1) * 100]
            for r, n, o, x in zip(shown, now, old, gr):
                if abs(float(r[2]) - n) > .051 or (o and abs(float(r[4]) - o) > .051) or abs(float(r[6]) - x) > .06: errs.append(f"page shows wrong number: {r}")
            if len(shown) != 3: errs.append("overview does not show three markets")
            cats = [r for r in P.values() if r["kind"] == "category"]
            tab = {r.split("\t")[0]: [c.replace("\u2212", "-").replace(",", "").replace("+", "").replace("%", "") for c in r.split("\t")[1:]] for r in g.inner_text("#types tbody").strip().split("\n")}
            for r in cats:
                for i, (a, o) in enumerate((("assets", "assets_prev_year"), ("sales_quarter", "sales_quarter_prev_year"), ("sales_ytd", "sales_ytd_prev_year"))):
                    v = tab[r["name"]][i * 3:i * 3 + 3]; a, o = float(r[a]), float(r[o])
                    if abs(float(v[0]) - a / 1000) > .051 or abs(float(v[1]) - o / 1000) > .051 or (v[2] == "n/a") != (not (a > 0 and o > 0)) or (v[2] != "n/a" and abs(float(v[2]) - (a / o - 1) * 100) > .051): errs.append(f"wrong row {r['name']}: {v}")
            want = [r["id"] for r in json.load(open(R / "data/regulation.json"))["items"] if r["date"] >= datetime.date.today().isoformat()] + [r["id"] for r in json.load(open(R / "data/news.json"))["items"]]
            got = g.evaluate("[...document.querySelectorAll('[data-id]')].map(e => e.dataset.id)")
            if sorted(want) != sorted(got): errs.append(f"feed entries missing on the page: {set(want) ^ set(got)}")
        g.screenshot(path=str(R / "screenshots" / f"{name}_{label}.png"), full_page=True)
    g = b.new_page(viewport={"width": 1200, "height": 630}); g.goto(url); g.wait_for_selector("html[data-ready=ok]"); g.evaluate("document.fonts.ready"); g.screenshot(path=str(R / "assets/preview.png"))
    b.close()
srv.shutdown()
if errs: sys.exit("PAGE CHECK FAILED\n" + "\n".join(errs))
# keep one picture per month, plus one whenever the figures change
for f in glob.glob(str(R / "screenshots/*.png")):
    n = pathlib.Path(f).name
    if n[:7] == name[:7] and n[10:].rsplit("_", 1)[0] == name[10:] and n[:10] != name[:10]: pathlib.Path(f).unlink()
rows = ""
for f in sorted(glob.glob(str(R / "screenshots/*_desktop.png")), reverse=True):
    n = pathlib.Path(f).name; m = re.match(r"(\S{10})_DE-(\S{7})_LU-(\S{7})_IE-(\S{7})_desktop", n)
    if not m: continue
    d = datetime.date.fromisoformat(m[1]); mo = lambda s: datetime.date.fromisoformat(s + "-01").strftime("%b %Y"); e = html.escape(n)
    rows += f'<tr><td>{d.day} {d:%B %Y}</td><td>{mo(m[2])}</td><td>{mo(m[3])}</td><td>{mo(m[4])}</td><td><a href="screenshots/{e}">Desktop</a></td><td><a href="screenshots/{e.replace("_desktop", "_phone")}">Phone</a></td></tr>\n'
css = re.search(r"<style>(.*?)</style>", src, re.S)[1]
(R / "archive.html").write_text(head("CoreMarkets, past updates") + f'<style>{css}</style></head><body><div class="fm"><div class="fm-in"><header class="fm-mast"><h1>Past updates</h1><p>A picture of the page for every month and every change in the figures.</p></header><nav class="fm-rail"><a href="index.html">Back to CoreMarkets</a></nav><div class="fm-scroll" style="margin-top:28px"><table class="fm-t"><thead><tr><th>Updated</th><th>Germany</th><th>Luxembourg</th><th>Ireland</th><th colspan="2">Screenshots</th></tr></thead><tbody>\n{rows}</tbody></table></div></div></div></body></html>\n', encoding="utf-8")
print("PAGE CHECK PASSED", name)
