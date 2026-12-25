# CoreMarkets

Fund markets in Germany, Luxembourg and Ireland, compared with last year.

- `index.html`: the page (built, do not edit). `archive.html`: past updates.
- `data/`: the figures. `src/page.html`: the page source.
- `reports/latest.json`: result of the last number check. `reports/readings.json`: the second reading it used.
- `data/regulation.json`, `data/news.json`: regulation coming up and fund launches, each with a source. `tools/verify_feed.py` checks them.
- `screenshots/`: desktop and phone picture for every month and every change in the figures.
- `data/feed_seen.json`: written by the build, marks regulation entries as New or Changed for 35 days.

Update: change `data/`, write a fresh second reading to `reports/readings.json`, then run
`python3 tools/verify.py && python3 tools/build.py`. The build stops if any number fails.

Sources: [BVI](https://www.bvi.de/en/services/statistics-and-research/investment-statistic/), [CSSF](https://www.cssf.lu/en/statistics/), [Irish Funds](https://www.irishfunds.ie/facts-figures/industry-statistics/). The regulation list is an overview, not legal advice. Independent summary, not affiliated with these organisations. Not investment advice.
Fonts: Libre Franklin (SIL Open Font License). Charts: D3 (ISC).
