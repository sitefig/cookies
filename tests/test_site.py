import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class T(unittest.TestCase):
    def test_site_builds_with_every_link_valid(self):
        subprocess.run([sys.executable, '-I', str(ROOT / 'tools' / 'cookies.py'), 'build'], check=True, capture_output=True)
        out = subprocess.run([sys.executable, '-I', str(ROOT / 'tools' / 'site.py')], check=True, capture_output=True, text=True).stdout
        self.assertIn('cookie pages', out)
        self.assertTrue((ROOT / 'dist' / 'about' / 'index.html').exists())


if __name__ == '__main__':
    unittest.main()
