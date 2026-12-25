// Loads the CSV files and redraws the page. Stands in for the dashboard's own data layer.
(() => {
  const files = ['quarters', 'positions', 'luxembourg', 'ireland'];
  const raw = {}, calcs = {}, draws = {};
  let status = 'loading';
  const parse = t => { const [h, ...r] = t.trim().split(/\r?\n/).map(l => l.split(',')); return r.map(c => Object.fromEntries(h.map((k, i) => [k, c[i] === '' ? null : c[i]]))); };
  const data = id => {
    if (status !== 'ok') return {status, data: calcs[id] ? null : []};
    if (calcs[id]) return {status: 'ok', data: calcs[id].fn(...calcs[id].inputs.map(k => data(k).data))};
    return raw[id] ? {status: 'ok', data: raw[id]} : {status: 'missing', data: []};
  };
  const run = n => document.querySelectorAll('[data-draw="' + n + '"]').forEach(e => draws[n](e));
  const all = () => Object.keys(draws).forEach(run);
  window.dash = {data, calc: (id, o) => { calcs[id] = o; }, draw: (n, f) => { if (f) draws[n] = f; run(n); }};
  Promise.all(files.map(f => fetch('data/' + f + '.csv', {cache: 'no-cache'}).then(r => { if (!r.ok) throw new Error(f); return r.text(); }).then(t => { raw[f] = parse(t); })))
    .then(() => Promise.all(['regulation', 'news'].map(f => fetch('data/' + f + '.json', {cache: 'no-cache'}).then(r => r.json()).then(j => { raw[f] = j.items; raw[f + '_checked'] = j.checked; }, () => {})).concat([['report', 'reports/latest.json'], ['seen', 'data/feed_seen.json']].map(([k, u]) => fetch(u, {cache: 'no-cache'}).then(r => r.json()).then(j => { raw[k] = j; }, () => {})))))
    .then(() => { status = 'ok'; }, () => { status = 'error'; const n = document.getElementById('load-error'); if (n) n.hidden = false; })
    .then(() => { all(); document.documentElement.dataset.ready = status; });
  let w = innerWidth, t;
  addEventListener('resize', () => { if (innerWidth !== w) { w = innerWidth; clearTimeout(t); t = setTimeout(all, 120); } });
})();
