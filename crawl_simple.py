#!/usr/bin/env python3
"""Simplified round-robin cookie crawler.

Starts immediately, cycles through domains, extracts cookie names,
saves new entries, stops at 20,000+ total entries.
"""

import json
import re
import sys
import time
import hashlib
from pathlib import Path
from urllib.error import URLError, HTTPError
from urllib.request import Request, urlopen

TARGET_ENTRIES = 20000
REQUEST_DELAY = 3.0

DB_PATH = Path("cookie")
DB_PATH.mkdir(exist_ok=True)

# Track domain state in memory (simple lists)
cookiesearch_done = set()
cookiesearch_start = 2

cookiedatabase_idx = 0
single_domains_done = set()

DOMAINS = [
    {
        "name": "cookiesearch.org",
        "base": "https://www.cookiesearch.org/cookies/",
        "type": "paginated",
        "start": cookiesearch_start,
        "end": 5179,
    },
    {
        "name": "cookiedatabase.org",
        "base": "https://cookiedatabase.org/",
        "pages": ["cookie", "cookies", "database"],
        "type": "fixed",
    },
    {
        "name": "cookie.is",
        "base": "https://www.cookie.is/",
        "type": "single",
    },
    {
        "name": "kukie.io",
        "base": "https://kukie.io/cookie-database",
        "type": "single",
    },
    {
        "name": "cookieconsent.com",
        "base": "https://www.cookieconsent.com/cookies",
        "type": "single",
    },
    {
        "name": "cookie-script.com",
        "base": "https://cookie-script.com/cookie-scanner",
        "type": "single",
    },
    {
        "name": "cooki.fi",
        "base": "https://cooki.fi/cookies",
        "type": "single",
    },
    {
        "name": "freecookiedatabase.com",
        "base": "https://freecookiedatabase.com/cookie",
        "type": "single",
    },
]


def cookie_id(name):
    return hashlib.sha256(name.lower().encode("utf-8")).hexdigest()


def entry_exists(name):
    return (DB_PATH / f"{cookie_id(name)}.json").exists()


def fetch_page(url, retries=3):
    for attempt in range(retries):
        try:
            req = Request(url, headers={"User-Agent": "SitefigCookieCrawler/1.0"})
            with urlopen(req, timeout=45) as r:
                return r.status, r.read().decode("utf-8", errors="replace"), None
        except HTTPError as e:
            return e.code, None, str(e)
        except URLError as e:
            if attempt < retries - 1:
                time.sleep(REQUEST_DELAY * (attempt + 1))
                continue
            return None, None, str(e)
        except Exception as e:
            if attempt < retries - 1:
                time.sleep(REQUEST_DELAY * (attempt + 1))
                continue
            return None, None, str(e)
    return None, None, f"Failed after {retries} retries"


COOKIE_NAME_RE = re.compile(r'<p class="cookie-name">([^<]+)</p>')
EXTRACT_PATTERNS = [
    r"_ga[\w-]*", r"_gid[\w-]*", r"_fbp[\w-]*", r"_fbc[\w-]*",
    r"_gcl[\w-]*", r"cookie[_][a-z]+", r"hs[_][a-z]+",
    r"ide[\w-]*", r"auth[_][a-z]+", r"consent[_][a-z]+",
    r"pk[_][a-z]+", r"matomo[_][a-z]+", r"utm[_][a-z]+",
    r"_session[_][a-z0-9]*", r"cookieconsent[_][a-z0-9]*",
]


def extract_cookie_names(html):
    names = set()
    for m in COOKIE_NAME_RE.findall(html):
        names.add(m.strip().lower())
    for pat in EXTRACT_PATTERNS:
        for m in re.findall(pat, html, re.IGNORECASE):
            names.add(m.strip().lower())
    return names


def save_entry(name, domain):
    id_ = cookie_id(name)
    entry = {
        "category": "statistics",
        "duration": "",
        "id": id_,
        "name": name,
        "party": "third",
        "purpose": {"en": f"Cookie: {name}"},
        "source": {"origin": "Round-robin crawl", "url": f"https://{domain}"},
        "stored_in": "cookie",
        "vendor": domain,
        "verified": False,
    }
    (DB_PATH / f"{id_}.json").write_text(json.dumps(entry, sort_keys=True) + "\n",
                                         encoding="utf-8")


def count_entries():
    return len(list(DB_PATH.glob("*.json")))


def main():
    current = count_entries()
    print(f"Starting with {current} entries, target {TARGET_ENTRIES}")

    if current >= TARGET_ENTRIES:
        print("Already at target.")
        return

    round_num = 0

    while current < TARGET_ENTRIES:
        round_num += 1
        print(f"\n=== Round {round_num} ===", flush=True)

        made_progress = False

        for d in DOMAINS:
            if current >= TARGET_ENTRIES:
                break

            url = None
            if d["type"] == "paginated":
                # Find next page not yet crawled
                for pg in range(d["start"], d["end"] + 1):
                    pg_key = f"pg_{d['name']}_{pg}"
                    if pg_key not in cookiesearch_done:
                        url = f"{d['base']}?pg={pg}"
                        break
            elif d["type"] == "fixed":
                if cookiedatabase_idx < len(d["pages"]):
                    page = d["pages"][cookiedatabase_idx]
                    cookiedatabase_idx += 1
                    url = d["base"] + page if not d["base"].endswith("/") else d["base"] + page
            elif d["type"] == "single":
                if d["name"] not in single_domains_done:
                    url = d["base"]

            if url is None:
                print(f"  {d['name']}: already done", flush=True)
                continue

            print(f"  {d['name']} ...", end="", flush=True)
            status, html, err = fetch_page(url)

            if status != 200 or html is None:
                print(f" FAIL ({err or status})", flush=True)
                time.sleep(REQUEST_DELAY)
                continue

            names = extract_cookie_names(html)
            new_count = 0
            for name in sorted(names):
                if current >= TARGET_ENTRIES:
                    break
                if entry_exists(name):
                    continue
                save_entry(name, d["name"])
                current += 1
                new_count += 1

            # Mark page as done
            if d["type"] == "paginated":
                pg = int(url.split("pg=")[-1]) if "pg=" in url else 0
                cookiesearch_done.add(f"pg_{d['name']}_{pg}")
            elif d["type"] == "fixed":
                pass  # idx already incremented
            elif d["type"] == "single":
                single_domains_done.add(d["name"])

            made_progress = True
            print(f" +{new_count}", flush=True)
            time.sleep(REQUEST_DELAY)

        if not made_progress:
            print("No progress this round, breaking", flush=True)
            break

    print(f"\n=== COMPLETE ===")
    print(f"Total entries: {count_entries()}")
    print(f"Target: {TARGET_ENTRIES}")


if __name__ == "__main__":
    main()