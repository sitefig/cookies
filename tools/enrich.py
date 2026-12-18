"""The published record of a cookie: the 17 fields of the reference list, built from the entry.

Three kinds of field, and every record says which is which in `provenance`:
  source   copied from the cookie's source (name, vendor, category, purpose, party, duration, reference sources)
  derived  worked out by a fixed rule from those fields (risk, data class, expiration, consent, removal)
  empty    not collected yet (prevalence, technical purpose, and vendor links we have not opened)
An empty field is an empty string. Nothing here is invented.
"""
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
VENDORS = json.loads((HERE / 'vendors.json').read_text(encoding='utf-8')) if (HERE / 'vendors.json').exists() else {}
UNIT = {'second': 1, 'minute': 60, 'hour': 3600, 'day': 86400, 'week': 604800, 'month': 2592000, 'year': 31536000}
DATA_CLASS = {
    'necessary': 'Service or session state',
    'preferences': 'Preference setting',
    'statistics': 'Usage measurement',
    'marketing': 'Advertising and tracking data',
}
RISK_RULE = ('Points: marketing 3, statistics 1, preferences 0, necessary 0; third-party +2; lasts a year or more +2, '
             'a month or more +1. Total 5 or more is high, 2 to 4 medium, 0 or 1 low.')


ALIAS = {'sec': 'second', 'secs': 'second', 'min': 'minute', 'mins': 'minute', 'hr': 'hour', 'hrs': 'hour'}


def seconds(duration):
    """Seconds as the source states them, 0 for a session cookie, None when unstated or not understood.
    A cookie that never expires counts as ten years."""
    d = duration.strip().lower()
    if not d:
        return None
    if d.startswith(('session', 'end of session')) or d in ('when you close the browser', 'browser session'):
        return 0
    if d in ('forever', 'unlimited', 'never', 'persistent', 'permanent'):
        return 10 * UNIT['year']
    m = re.fullmatch(r'(\d+(?:\.\d+)?)\s*([a-z]+?)s?', d)
    if m:
        unit = ALIAS.get(m[2], ALIAS.get(m[2] + 's', m[2]))
        if unit in UNIT:
            return int(float(m[1]) * UNIT[unit])
    return None


def risk(e, secs):
    pts, why = 0, []
    cat = e['category']
    pts += {'marketing': 3, 'statistics': 1}.get(cat, 0)
    why.append({'marketing': 'Marketing cookies are used to follow visitors for advertising.',
                'statistics': 'Statistics cookies measure how visitors use a site.',
                'preferences': 'Preference cookies remember a choice.',
                'necessary': 'Necessary cookies keep a site working.'}[cat])
    if e['party'] == 'third':
        pts += 2
        why.append('A third party sets it.')
    if secs is not None and secs >= UNIT['year']:
        pts += 2
        why.append('It lasts a year or more.')
    elif secs is not None and secs >= UNIT['month']:
        pts += 1
        why.append('It lasts a month or more.')
    level = 'high' if pts >= 5 else 'medium' if pts >= 2 else 'low'
    return level, ' '.join(why)


def record(e):
    secs = seconds(e['duration'])
    level, why = risk(e, secs)
    v = VENDORS.get(e['vendor'], {})
    return {
        'cookie': e['name'],
        'vendor': e['vendor'],
        'category': e['category'],
        'purpose': e['purpose']['en'],
        'risk_level': level,
        'risk_reasoning': why,
        'data_classification': DATA_CLASS[e['category']],
        'prevalence': '',
        'technical_purpose': '',
        'vendor_url': v.get('url', ''),
        'privacy_policy_url': v.get('privacy_url', ''),
        'reference_sources': e['source']['origin'] + (' ' + e['source']['url'] if e['source']['url'] else ''),
        'party_type': e['party'],
        'expiration_type': 'unknown' if secs is None else 'session' if secs == 0 else 'persistent',
        'expiration_duration': e['duration'],
        'consent_category': ('exempt when strictly necessary' if e['category'] == 'necessary'
                             else 'consent required before it is set'),
        'how_to_remove': 'See https://cookie-database.com/remove/ and delete the cookie in your browser settings.',
        'id': e['id'],
        'verified': e['verified'],
        'provenance': {
            'source': ['cookie', 'vendor', 'category', 'purpose', 'reference_sources', 'party_type', 'expiration_duration'],
            'derived': ['risk_level', 'risk_reasoning', 'data_classification', 'expiration_type', 'consent_category', 'how_to_remove'],
            'empty_until_collected': ['prevalence', 'technical_purpose'] + [k for k, x in (('vendor_url', v.get('url')), ('privacy_policy_url', v.get('privacy_url'))) if not x],
        },
    }
