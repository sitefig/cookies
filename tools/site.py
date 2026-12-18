"""Builds the cookie reference pages into dist/, after `cookies.py build`.

  python3 -I tools/site.py [--base https://example.org/path]

Pages: home, one page per cookie, one per vendor, one per category, A to Z lists, about.
The base address defaults to https://cookie-database.com; --base overrides it (a test build, say). dist/CNAME names the domain for GitHub Pages.
A cookie page whose purpose text is shorter than 30 characters is written with noindex and stays out of the
sitemap, so thin pages are not offered to search engines. The build fails on a page without exactly one h1,
a skipped heading level, a duplicate id, an em dash or an internal link that does not exist.
"""
import html
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cookies as c
import enrich

DIST = c.DIST
DOMAIN = 'cookie-database.com'  # owner, 2026-12-18
_i = sys.argv.index('--base') + 1 if '--base' in sys.argv else 0
BASE = (sys.argv[_i] if _i and _i < len(sys.argv) else f'https://{DOMAIN}').rstrip('/')
e = lambda s: html.escape(str(s).replace('\u2014', '-'), quote=True)  # source texts sometimes carry em dashes
CATEGORY = {
    'necessary': ('Necessary', 'Cookies a site needs to work: keeping a session, remembering a consent choice, load balancing. A cookie set by a third party is never listed here.'),
    'preferences': ('Preferences', 'Cookies that remember a choice, such as a language, a layout or a login helper. Sources often call these functional.'),
    'statistics': ('Statistics', 'Cookies that count visits and measure how a site is used.'),
    'marketing': ('Marketing', 'Cookies that follow visitors between sites to show or measure advertising.'),
}
CSS = """:root{color-scheme:dark}*{box-sizing:border-box}
body{margin:0;background:#121316;color:#bcc1c9;font:1rem/1.6 system-ui,Arial,sans-serif}
.wrap{max-width:62rem;margin:0 auto;padding:0 1.25rem}
h1,h2,h3{color:#f2f3f5;line-height:1.2}h1{font-size:2rem}h2{font-size:1.4rem;margin-top:2rem}
a{color:#ffd60a;text-decoration:underline;overflow-wrap:anywhere}
.skip{position:absolute;left:-999rem}.skip:focus{left:1rem;top:1rem;background:#1b1c20;padding:.75rem}
:focus-visible{outline:3px solid #ffd60a;outline-offset:3px}
nav ul,.plain{list-style:none;padding:0;margin:0;display:flex;flex-wrap:wrap;gap:.25rem 1rem}
nav a{display:inline-block;min-height:44px;padding:.6rem .25rem}
header,footer{border-bottom:1px solid #383b42;padding:.5rem 0}footer{border:0;border-top:1px solid #383b42;margin-top:3rem;padding:1.5rem 0;color:#8f959f}
.brand{font-weight:700;color:#f2f3f5}
dl{display:grid;grid-template-columns:minmax(7rem,max-content) 1fr;gap:.5rem 1.25rem}dt{color:#8f959f}dd{margin:0;min-width:0}
code{font-family:ui-monospace,monospace;overflow-wrap:anywhere;color:#f2f3f5}
table{border-collapse:collapse;width:100%}th{text-align:left;color:#f2f3f5;border-bottom:3px solid #ffd60a}td,th{padding:.5rem .75rem .5rem 0;border-bottom:1px solid #6b7079;vertical-align:top}
.tablewrap{overflow-x:auto;max-width:100%}.muted{color:#8f959f}
.btn{display:inline-block;background:#ffd60a;color:#121316;border:2px solid transparent;border-radius:6px;padding:.7rem 1.1rem;min-height:44px;font-weight:700;text-decoration:none}
.cols{columns:16rem;list-style:none;padding:0}.cols li{break-inside:avoid;padding:.15rem 0}
"""
SITEMAP = []


def page_slug(name, ident, taken):
    s = re.sub(r'[^a-z0-9]+', '-', name.lower().replace('*', '-star')).strip('-')[:60] or 'cookie'
    if s in taken:
        s = f'{s}-{ident[:6]}'
    taken.add(s)
    return s


def write(path, title, desc, body, index=True):
    doc = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)} - Sitefig cookie database</title>
<meta name="description" content="{e(desc[:155])}">
{f'<link rel="canonical" href="{e(BASE + path)}">' if BASE else ''}
<link rel="stylesheet" href="/site.css">
{'' if index else '<meta name="robots" content="noindex">'}
</head>
<body>
<a class="skip" href="#main">Skip to main content</a>
<header><div class="wrap"><nav aria-label="Main"><ul><li><a class="brand" href="/">Cookie database</a></li><li><a href="/a-z/a/">A to Z</a></li><li><a href="/category/marketing/">Categories</a></li><li><a href="/vendors/">Vendors</a></li><li><a href="/about/">About</a></li></ul></nav></div></header>
<main id="main" tabindex="-1" class="wrap">
{body}
</main>
<footer><div class="wrap"><p>Entries are listed as their sources describe them and are not verified by a person unless a page says so. Data: <a href="/index/all.json">all.json</a>, <a href="/export/cookies.csv">cookies.csv</a>. <a href="/about/">Sources and licence</a>. <a href="https://github.com/sitefig/cookies">Source on GitHub</a>.</p></div></footer>
</body>
</html>
"""
    levels = [int(x) for x in re.findall(r'<h([1-6])[ >]', doc)]
    problems = []
    if levels.count(1) != 1:
        problems.append('needs exactly one h1')
    if any(b - a > 1 for a, b in zip(levels, levels[1:])):
        problems.append('skips a heading level')
    ids = re.findall(r' id="([^"]+)"', doc)
    if len(ids) != len(set(ids)):
        problems.append('duplicate id')
    if '—' in doc:
        problems.append('em dash')
    if problems:
        sys.exit(f'{path}: {", ".join(problems)}')
    out = DIST / path.strip('/') / 'index.html'
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(doc, encoding='utf-8')
    if index:
        SITEMAP.append(path)


def row_table(entries, slugs):
    rows = ''.join(
        f'<tr><th scope="row"><a href="/cookie/{slugs[x["id"]]}/"><code>{e(x["name"])}</code></a></th><td>{e(x["vendor"])}</td>'
        f'<td>{e(CATEGORY[x["category"]][0])}</td><td>{e(x["party"])}-party</td><td>{e(x["duration"] or "not stated")}</td></tr>' for x in entries)
    return ('<div class="tablewrap" role="region" aria-label="Cookie list" tabindex="0"><table><caption class="muted">Cookies, with vendor, category, party and duration</caption>'
            '<thead><tr><th scope="col">Name</th><th scope="col">Vendor</th><th scope="col">Category</th><th scope="col">Party</th><th scope="col">Duration</th></tr></thead>'
            f'<tbody>{rows}</tbody></table></div>')


def main():
    entries, errs = c.load()
    if errs:
        sys.exit(f'{len(errs)} data errors; run cookies.py check')
    entries.sort(key=lambda x: x['name'].lower())
    taken, slugs = set(), {}
    for x in entries:
        slugs[x['id']] = page_slug(x['name'], x['id'], taken)
    by_vendor, by_cat, by_letter = defaultdict(list), defaultdict(list), defaultdict(list)
    for x in entries:
        by_vendor[x['vendor']].append(x)
        by_cat[x['category']].append(x)
        first = x['name'][:1].lower()
        by_letter[first if first.isalpha() else 'other'].append(x)
    (DIST / 'site.css').write_text(CSS)
    (DIST / 'CNAME').write_text(DOMAIN + '\n')
    for x in entries:
        thin = len(x['purpose']['en']) < 30
        cat, _ = CATEGORY[x['category']]
        src = x['source']
        status = ('Checked by a person against the source page.' if x['verified'] else 'Not checked by a person. This is what the source says.')
        same = [y for y in by_vendor[x['vendor']] if y['id'] != x['id']][:12]
        body = f'<p class="muted"><a href="/vendor/{c.slug(x["vendor"])}/">{e(x["vendor"])}</a>, {e(cat.lower())}</p><h1><code>{e(x["name"])}</code> cookie: what it does</h1>'
        body += f'<p>{e(x["purpose"]["en"])}</p><h2>Details</h2><dl><dt>Name</dt><dd><code>{e(x["name"])}</code>'
        body += (' (a family of names that start the same way)' if x['name'].endswith('*') else '') + '</dd>'
        body += f'<dt>Vendor</dt><dd><a href="/vendor/{c.slug(x["vendor"])}/">{e(x["vendor"])}</a></dd>'
        body += f'<dt>Category</dt><dd><a href="/category/{x["category"]}/">{e(cat)}</a></dd><dt>Party</dt><dd>{e(x["party"])}-party</dd>'
        body += f'<dt>Duration</dt><dd>{e(x["duration"] or "not stated by the source")}</dd><dt>Stored in</dt><dd>{e(x["stored_in"])}</dd></dl>'
        rec = enrich.record(x)
        lvl = rec['risk_level']
        body += '<h2>Risk and handling</h2><dl>'
        body += f'<dt>Risk level</dt><dd>{e(lvl.capitalize())}. {e(rec["risk_reasoning"])} <span class="muted">Our rating, by <a href="/about/#risk">a fixed rule</a>.</span></dd>'
        body += f'<dt>Data classification</dt><dd>{e(rec["data_classification"])} <span class="muted">(derived from the category)</span></dd>'
        body += f'<dt>Expiration</dt><dd>{e(rec["expiration_type"].capitalize())}' + (f', {e(rec["expiration_duration"])}' if rec['expiration_duration'] else '') + '</dd>'
        body += f'<dt>Consent</dt><dd>{e(rec["consent_category"].capitalize())}. <span class="muted">Directive 2002/58/EC, Article 5(3). A rule of thumb, not legal advice.</span></dd>'
        if rec['vendor_url']:
            body += f'<dt>Vendor website</dt><dd><a href="{e(rec["vendor_url"])}">{e(rec["vendor_url"])}</a></dd>'
        if rec['privacy_policy_url']:
            body += f'<dt>Privacy policy</dt><dd><a href="{e(rec["privacy_policy_url"])}">{e(rec["privacy_policy_url"])}</a></dd>'
        body += '<dt>How to remove</dt><dd><a href="/remove/">Delete it in your browser</a>. It comes back if the site sets it again.</dd></dl>'
        body += f'<h2>Where this comes from</h2><p>{e(status)} Source: {e(src["origin"])}.' + (f' <a href="{e(src["url"])}">Source page</a>.' if src['url'] else '') + '</p>'
        body += ('<p>The category is our mapping of the source\'s own label. A third-party cookie is never listed as necessary.</p>')
        if same:
            body += f'<h2>Other cookies from {e(x["vendor"])}</h2><ul class="plain">' + ''.join(f'<li><a href="/cookie/{slugs[y["id"]]}/"><code>{e(y["name"])}</code></a></li>' for y in same) + '</ul>'
        body += '<h2>Check your own site</h2><p>See which of these cookies your site sets, before and after consent. <a class="btn" href="https://sus.bot">Check 10 pages free</a></p>'
        write(f'/cookie/{slugs[x["id"]]}/', f'{x["name"]} cookie', x['purpose']['en'], body, index=not thin)
    for v, rs in sorted(by_vendor.items()):
        cats = ', '.join(sorted({CATEGORY[r['category']][0].lower() for r in rs}))
        body = f'<h1>{e(v)} cookies</h1><p>{len(rs)} cookies listed for {e(v)}, in the categories {e(cats)}.</p>' + row_table(rs, slugs)
        write(f'/vendor/{c.slug(v)}/', f'{v} cookies', f'{len(rs)} cookies set by {v}: names, purposes and durations.', body, index=len(rs) >= 3)
    top = sorted(by_vendor.items(), key=lambda kv: -len(kv[1]))
    write('/vendors/', 'Vendors', 'Every vendor in the cookie database.', '<h1>Vendors</h1><ul class="cols">' + ''.join(f'<li><a href="/vendor/{c.slug(v)}/">{e(v)}</a> ({len(rs)})</li>' for v, rs in sorted(by_vendor.items(), key=lambda kv: kv[0].lower())) + '</ul>')
    for cat, (label, text) in CATEGORY.items():
        write(f'/category/{cat}/', f'{label} cookies', text, f'<h1>{e(label)} cookies</h1><p>{e(text)}</p><p>{len(by_cat[cat])} cookies.</p>' + row_table(by_cat[cat], slugs))
    letters = sorted(by_letter, key=lambda k: (k == 'other', k))
    nav = '<nav aria-label="Letters"><ul class="plain">' + ''.join(f'<li><a href="/a-z/{k}/">{e(k.upper() if k != "other" else "Other")}</a></li>' for k in letters) + '</ul></nav>'
    for k in letters:
        write(f'/a-z/{k}/', f'Cookies starting with {k.upper()}', f'{len(by_letter[k])} cookies whose name starts with {k}.', f'<h1>Cookies starting with {e(k.upper() if k != "other" else "a digit or symbol")}</h1>{nav}' + row_table(by_letter[k], slugs))
    home = (f'<h1>Cookie database</h1><p>What {len(entries):,} cookies do, who sets them and how long they last. Look up a name, a vendor or a category.</p>'
            '<h2>Browse</h2><nav aria-label="Letters on the home page"><ul class="plain">' + ''.join(f'<li><a href="/a-z/{k}/">{e(k.upper() if k != "other" else "Other")}</a></li>' for k in letters) + '</ul></nav>'
            '<h2>Categories</h2><ul>' + ''.join(f'<li><a href="/category/{k}/">{e(v[0])}</a> ({len(by_cat[k])}): {e(v[1])}</li>' for k, v in CATEGORY.items()) + '</ul>'
            '<h2>Largest vendors</h2><ul class="cols">' + ''.join(f'<li><a href="/vendor/{c.slug(v)}/">{e(v)}</a> ({len(rs)})</li>' for v, rs in top[:24]) + '</ul><p><a href="/vendors/">All vendors</a></p>'
            '<h2>Check your own site</h2><p>See which cookies your site sets, before and after consent. <a class="btn" href="https://sus.bot">Check 10 pages free</a></p>')
    write('/', 'Cookie database', f'What {len(entries):,} cookies do, who sets them and how long they last.', home)
    write('/remove/', 'How to remove a cookie', 'Delete a cookie in Chrome, Firefox, Safari and Edge.',
          '<h1>How to remove a cookie</h1><p>A cookie belongs to the site that set it. Deleting it logs you out of that site and resets what it remembered. A site can set it again on your next visit.</p>'
          '<h2>Chrome</h2><ol><li>Open Settings, then Privacy and security, then Third-party cookies or Cookies and other site data.</li><li>Choose See all site data and permissions.</li><li>Search for the site and delete its data.</li></ol>'
          '<h2>Firefox</h2><ol><li>Open Settings, then Privacy and Security.</li><li>Under Cookies and Site Data, choose Manage Data.</li><li>Search for the site, select it and remove it.</li></ol>'
          '<h2>Safari</h2><ol><li>Open Settings, then Privacy.</li><li>Choose Manage Website Data.</li><li>Search for the site and remove it.</li></ol>'
          '<h2>Edge</h2><ol><li>Open Settings, then Cookies and site permissions.</li><li>Choose Manage and delete cookies and site data, then See all cookies and site data.</li><li>Search for the site and remove it.</li></ol>'
          '<p class="muted">Menu names change between versions. To stop a cookie coming back, use the choice in the site\'s cookie banner or block cookies in the browser.</p>')
    write('/about/', 'About this database', 'Sources, licence and method of the cookie database.',
          '<h1>About this database</h1><h2>Sources</h2><p>Most entries come from the <a href="https://github.com/jkwakman/Open-Cookie-Database">Open Cookie Database</a> (Apache-2.0). The rest come from vendor documentation and a few open lists. Each page names its source.</p>'
          '<h2>What unverified means</h2><p>Almost no entry has been checked by a person. We copy what the source says, and we do not invent names, durations or purposes.</p>'
          '<h2>Categories</h2><p>We map each source label to necessary, preferences, statistics or marketing. A third-party cookie is never necessary.</p>'
          '<h2>Data</h2><p>The full list is in <a href="/index/all.json">all.json</a>. See <a href="https://github.com/jkwakman/Open-Cookie-Database/blob/master/LICENSE">the source license</a>. Attribution is kept in the repository.</p>'
          '<h2 id="risk">How the risk level is set</h2><p>' + e(enrich.RISK_RULE) + '</p><p>It is our rule, applied the same way to every cookie. It is not a legal finding.</p>'
          '<h2>Fields</h2><p>Each cookie has 17 fields in <a href="/export/cookies.csv">cookies.csv</a> and <a href="/export/cookies.json">cookies.json</a>. Name, vendor, category, purpose, party, duration and reference sources come from the source. Risk, data classification, expiration type, consent and removal are derived by fixed rules. Prevalence and technical purpose are empty until we measure them. Vendor website and privacy policy appear only for vendors whose pages we opened.</p>'
          '<h2>Mistakes</h2><p>A cookie can be listed wrongly. <a href="https://github.com/sitefig/cookies/issues">Open an issue on GitHub</a> with the cookie and a link to the vendor\'s page, and we will correct it.</p>')
    import csv
    import json
    (DIST / 'detail').mkdir(exist_ok=True)
    (DIST / 'export').mkdir(exist_ok=True)
    records = [enrich.record(x) for x in entries]
    for r in records:
        (DIST / 'detail' / (r['id'] + '.json')).write_text(c.dumps(r), encoding='utf-8')
    (DIST / 'export' / 'cookies.json').write_text(json.dumps({'version': 1, 'count': len(records), 'cookies': records}, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    cols = [k for k in records[0] if k != 'provenance']
    with (DIST / 'export' / 'cookies.csv').open('w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, cols, extrasaction='ignore')
        w.writeheader()
        w.writerows(records)
    if BASE:
        (DIST / 'sitemap.xml').write_text('<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                                          + ''.join(f'<url><loc>{e(BASE + p)}</loc></url>' for p in sorted(SITEMAP)) + '</urlset>')
        (DIST / 'robots.txt').write_text(f'User-agent: *\nAllow: /\nSitemap: {BASE}/sitemap.xml\n')
    # every internal link must exist
    pages = {'/' + str(p.parent.relative_to(DIST)) + '/' for p in DIST.rglob('index.html')} | {'//'}
    pages.add('/')
    broken = set()
    for p in DIST.rglob('index.html'):
        for h in re.findall(r'href="(/[^"]*)"', p.read_text()):
            target = h.split('#')[0]
            if target not in pages and not (DIST / target.lstrip('/')).is_file():
                broken.add(h)
    if broken:
        sys.exit(f'broken links: {sorted(broken)[:10]}')
    print(f'{len(entries)} cookie pages, {len(by_vendor)} vendors, {len(SITEMAP)} indexable pages')


if __name__ == '__main__':
    main()
