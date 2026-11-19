import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'tools'))
import cookies as c


def entry(name='_ga', **kw):
    e = {'category': 'statistics', 'duration': '', 'id': c.ref(name), 'name': name, 'party': 'first', 'purpose': {'en': 'x'},
         'source': {'origin': 'test', 'url': ''}, 'stored_in': 'cookie', 'vendor': 'V', 'verified': False}
    e.update(kw)
    return e


class T(unittest.TestCase):
    def errs(self, e):
        return c.check_entry(e, e['id'] + '.json')

    def test_shipped_data_is_valid(self):
        entries, errs = c.load()
        self.assertEqual(errs, [])
        self.assertGreater(len(entries), 50)

    def test_reference_is_lower_case_sha256(self):
        self.assertEqual(c.ref('_GA'), c.ref('_ga'))
        self.assertEqual(len(c.ref('_ga_*')), 64)
        self.assertNotEqual(c.ref('_ga_*'), c.ref('_ga_'))

    def test_third_party_is_never_necessary(self):
        self.assertEqual(self.errs(entry()), [])
        self.assertEqual(self.errs(entry('x_id', party='third', category='necessary')), ['a third-party cookie is never category necessary'])

    def test_wildcard_rules(self):
        self.assertTrue(self.errs(entry('_g*')))        # too short
        self.assertTrue(self.errs(entry('a*bcd')))      # not at the end
        self.assertTrue(self.errs(entry('*')))
        self.assertEqual(self.errs(entry('_ga_*')), [])

    def test_id_and_fields(self):
        self.assertTrue(self.errs(entry(id='0' * 64)))
        self.assertTrue(self.errs(entry(category='analytics')))
        self.assertTrue(self.errs(entry(purpose={'xx': 'x'})))
        self.assertTrue(self.errs(entry(purpose={'de': 'x'})))   # en is required
        self.assertTrue(self.errs(entry(verified=True)))         # verified needs a url
        self.assertTrue(self.errs({**entry(), 'extra': 1}))

    def test_find(self):
        es = [entry('_ga'), entry('_ga_*'), entry('_gat*'), entry('_gat_x*')]
        self.assertEqual(c.find(es, '_GA')['name'], '_ga')
        self.assertEqual(c.find(es, '_ga_ABC123')['name'], '_ga_*')
        self.assertEqual(c.find(es, '_gat_xy')['name'], '_gat_x*')   # longest prefix
        self.assertIsNone(c.find(es, 'click_ck'))                    # unknown stays unknown

    def test_build_writes_index(self):
        self.assertEqual(c.build(), [])
        import json
        a = json.loads((c.DIST / 'index' / 'all.json').read_text())
        self.assertEqual(a['count'], len(a['cookies']))
        self.assertTrue((c.DIST / 'index' / 'vendor' / 'google.json').exists())


if __name__ == '__main__':
    unittest.main()
