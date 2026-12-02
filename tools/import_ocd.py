"""Import the Open Cookie Database CSV as unverified entries (ticket 187, owner 2026-12-01).

  python3 -I tools/import_ocd.py PATH_TO_open-cookie-database.csv [--write]

Source: https://github.com/jkwakman/Open-Cookie-Database (Apache-2.0, see NOTICE.md).
Existing files are never overwritten. Without --write it only prints the counts.
Skipped, and counted by reason: name already in cookie/, same name twice with different
categories (never guess), a third-party Security or Necessary cookie (never `necessary`),
a wildcard with fewer than 3 literal characters, an empty description.
"""
import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cookies as c

# Security maps to necessary, Personalization to preferences (owner, 2026-12-01).
CATEGORY = {'necessary': 'necessary', 'security': 'necessary', 'functional': 'preferences', 'personalization': 'preferences',
            'analytics': 'statistics', 'marketing': 'marketing'}
ORIGIN = 'Open Cookie Database (https://github.com/jkwakman/Open-Cookie-Database, Apache-2.0), imported 2026-12-02, not checked by a person'


def rows(path):
    for r in csv.DictReader(open(path, encoding='utf-8', newline='')):
        name = r['Cookie / Data Key name'].strip()
        if r['Wildcard match'].strip() == '1' and not name.endswith('*'):
            name += '*'
        yield name, r


def main(path, write):
    groups = defaultdict(list)
    for name, r in rows(path):
        groups[name.lower()].append((name, r))
    have = {e['id'] for e in c.load()[0]}
    skipped, made = Counter(), []
    for group in groups.values():
        name, r = group[0]
        cat = CATEGORY.get(r['Category'].strip().lower())
        if cat is None:
            skipped['unknown category'] += 1
        elif len({CATEGORY.get(g['Category'].strip().lower()) for _, g in group}) > 1:
            skipped['same name, different categories'] += 1
        elif c.ref(name) in have:
            skipped['already in cookie/'] += 1
        elif not r['Description'].strip():
            skipped['empty description'] += 1
        else:
            third = bool(r['Domain'].strip())
            e = {'category': cat, 'duration': r['Retention period'].strip(), 'id': c.ref(name), 'name': name,
                 'party': 'third' if third else 'first',
                 'purpose': {'en': r['Description'].strip().replace('<', '(').replace('>', ')')},
                 'source': {'origin': ORIGIN, 'url': ''}, 'stored_in': 'cookie',
                 'vendor': r['Data Controller'].strip() or r['Platform'].strip(), 'verified': False}
            bad = c.check_entry(e, e['id'] + '.json')
            if bad:
                skipped[bad[0]] += 1
            else:
                made.append(e)
    print(f'{len(made)} entries; skipped: {dict(skipped)}')
    if write:
        for e in made:
            (c.DATA / (e['id'] + '.json')).write_text(c.dumps(e), encoding='utf-8')


if __name__ == '__main__':
    main(sys.argv[1], '--write' in sys.argv)
