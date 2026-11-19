"""Checker, builder and lookup for the Sitefig cookie database. Standard library only. Always run with -I.

  python3 -I tools/cookies.py check          validate cookie/*.json (exit 1 on any error)
  python3 -I tools/cookies.py build          check, then write dist/ (cookie files, index/, vendors)
  python3 -I tools/cookies.py hash NAME      print the file reference of a name or pattern
  python3 -I tools/cookies.py find NAME      resolve a real cookie name the way consumers must
"""
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / 'cookie'
DIST = ROOT / 'dist'
CATEGORIES = ('necessary', 'preferences', 'statistics', 'marketing')
PARTIES = ('first', 'third')
STORED_IN = ('cookie', 'localStorage', 'sessionStorage')
LANGS = set('en bg cs da de el es et fi fr ga hr hu it lt lv mt nl pl pt ro sk sl sv'.split())  # English plus the 23 app languages
KEYS = {'category', 'duration', 'id', 'name', 'party', 'purpose', 'source', 'stored_in', 'vendor', 'verified'}
MIN_PREFIX = 3  # a wildcard must keep at least this many literal characters, so `_g*` cannot swallow half the jar


def ref(name):
    """File reference: sha256 hex of the lower-case name or pattern. A pattern is a name with one trailing `*`; the `*` is part of the hashed text."""
    return hashlib.sha256(name.lower().encode('utf-8')).hexdigest()


def slug(vendor):
    return re.sub(r'[^a-z0-9]+', '-', vendor.lower()).strip('-')


def dumps(e):
    return json.dumps(e, indent=2, sort_keys=True, ensure_ascii=False) + '\n'


def check_entry(e, fname):
    """Returns a list of error strings for one parsed entry."""
    errs = []
    if not isinstance(e, dict):
        return ['not an object']
    if set(e) != KEYS:
        errs.append(f'keys must be exactly {sorted(KEYS)}, got {sorted(set(e) ^ KEYS)} off')
        return errs
    name = e['name']
    if not isinstance(name, str) or not name or name != name.strip():
        errs.append('name must be a non-empty string without outer spaces')
        return errs
    if '*' in name[:-1] or name == '*':
        errs.append('a wildcard is one `*` at the end of the name only')
    if name.endswith('*') and len(name) - 1 < MIN_PREFIX:
        errs.append(f'a prefix needs at least {MIN_PREFIX} literal characters')
    if e['id'] != ref(name):
        errs.append(f'id is not sha256 of lower-case name ({ref(name)})')
    if fname != e['id'] + '.json':
        errs.append('file name must be <id>.json')
    if e['category'] not in CATEGORIES:
        errs.append(f'category must be one of {CATEGORIES}')
    if e['party'] not in PARTIES:
        errs.append(f'party must be one of {PARTIES}')
    if e['party'] == 'third' and e['category'] == 'necessary':
        errs.append('a third-party cookie is never category necessary')
    if e['stored_in'] not in STORED_IN:
        errs.append(f'stored_in must be one of {STORED_IN}')
    if not isinstance(e['vendor'], str) or not e['vendor']:
        errs.append('vendor must be a non-empty string')
    if not isinstance(e['duration'], str):
        errs.append('duration must be a string, empty when unknown')
    p = e['purpose']
    if not isinstance(p, dict) or 'en' not in p:
        errs.append('purpose must be an object of language -> text and have `en`')
    else:
        for k, v in p.items():
            if k not in LANGS:
                errs.append(f'purpose language {k} is not one of the 24 languages')
            if not isinstance(v, str) or not v.strip() or '<' in v or '>' in v:
                errs.append(f'purpose.{k} must be plain non-empty text')
    s = e['source']
    if not isinstance(s, dict) or set(s) != {'origin', 'url'} or not all(isinstance(v, str) for v in s.values()):
        errs.append('source must be {origin, url}, both strings')
    else:
        if not (s['origin'] or s['url']):
            errs.append('source needs an origin or a url')
        if s['url'] and not s['url'].startswith('https://'):
            errs.append('source.url must be https')
        if e['verified'] is True and not s['url']:
            errs.append('verified needs a source.url')
    if not isinstance(e['verified'], bool):
        errs.append('verified must be true or false')
    return errs


def load():
    """Returns (entries, errors) from cookie/*.json."""
    entries, errs = [], []
    for f in sorted(DATA.glob('*.json')):
        text = f.read_text(encoding='utf-8')
        try:
            e = json.loads(text)
        except ValueError as x:
            errs.append(f'{f.name}: invalid JSON ({x})')
            continue
        bad = check_entry(e, f.name)
        if not bad and text != dumps(e):
            bad = ['not canonical (sorted keys, 2-space indent, one final newline)']
        errs.extend(f'{f.name}: {m}' for m in bad)
        if not bad:
            entries.append(e)
    return entries, errs


def find(entries, name):
    """Exact match first (hash of the lower-case name), else the longest prefix pattern. None when unknown: never guess."""
    low = name.lower()
    by = {e['id']: e for e in entries}
    if ref(low) in by and not by[ref(low)]['name'].endswith('*'):
        return by[ref(low)]
    best = None
    for e in entries:
        n = e['name'].lower()
        if n.endswith('*') and low.startswith(n[:-1]) and (best is None or len(n) > len(best['name'])):
            best = e
    return best


def build():
    entries, errs = load()
    if errs:
        return errs
    if DIST.exists():
        shutil.rmtree(DIST)
    (DIST / 'cookie').mkdir(parents=True)
    (DIST / 'index' / 'vendor').mkdir(parents=True)
    for e in entries:
        (DIST / 'cookie' / (e['id'] + '.json')).write_text(dumps(e), encoding='utf-8')
    row = lambda e: {k: e[k] for k in ('id', 'name', 'vendor', 'category', 'party', 'verified')}
    rows = sorted((row(e) for e in entries), key=lambda r: r['name'].lower())
    head = {'version': 1, 'reference': 'sha256 of the lower-case name; a prefix pattern ends in * and the * is hashed', 'count': len(rows)}
    (DIST / 'index' / 'all.json').write_text(dumps({**head, 'cookies': rows}), encoding='utf-8')
    vendors = {}
    for r in rows:
        vendors.setdefault(r['vendor'], []).append(r)
    summary = []
    for v, rs in sorted(vendors.items()):
        (DIST / 'index' / 'vendor' / (slug(v) + '.json')).write_text(dumps({'vendor': v, 'slug': slug(v), 'count': len(rs), 'cookies': rs}), encoding='utf-8')
        summary.append({'vendor': v, 'slug': slug(v), 'count': len(rs)})
    (DIST / 'index' / 'vendors.json').write_text(dumps({'version': 1, 'vendors': summary}), encoding='utf-8')
    return []


def main(argv):
    cmd = argv[1] if len(argv) > 1 else ''
    if cmd in ('hash', 'find') and len(argv) == 3:
        if cmd == 'hash':
            print(ref(argv[2]))
        else:
            e = find(load()[0], argv[2])
            print(json.dumps(e, indent=2, ensure_ascii=False) if e else 'unknown')
        return 0
    if cmd in ('check', 'build') and len(argv) == 2:
        errs = build() if cmd == 'build' else load()[1]
        for m in errs:
            print(m)
        if not errs:
            print('ok', len(list(DATA.glob('*.json'))), 'cookies')
        return 1 if errs else 0
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv))
