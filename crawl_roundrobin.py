#!/usr/bin/env python3
"""Round-robin multi-domain cookie crawler.

Crawls all cookie listing domains in round-robin fashion, extracting
cookie names from each page. Goes slowly with delays between requests.
Stops when 20,000+ total entries are harvested.

Usage: python3 -I crawl_roundrobin.py
"""

import json
import re
import sys
import time
import hashlib
from pathlib import Path
from urllib.error import URLError, HTTPError
from urllib.request import Request, urlopen

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# Configuration
TARGET_ENTRIES = 20000
REQUEST_DELAY = 3.0  # seconds between requests (polite)
MAX_RETRIES = 3

DB_PATH = Path("cookie")
PROGRESS_FILE = Path("crawl_roundrobin_progress.json")


def cookie_id(name):
    """Generate SHA-256 hash id for a cookie name."""
    return hashlib.sha256(name.lower().encode("utf-8")).hexdigest()


def fetch_page(url, retries=MAX_RETRIES):
    """Fetch a page, returning (status_code, html_text_or_None, error_or_None)."""
    for attempt in range(retries):
        try:
            req = Request(url, headers={"User-Agent": "SitefigCookieCrawler/1.0"})
            with urlopen(req, timeout=45) as r:
                data = r.read().decode("utf-8", errors="replace")
                return r.status, data, None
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


def extract_cookie_names(html_text):
    """Extract cookie names from HTML text."""
    names = set()
    for m in COOKIE_NAME_RE.findall(html_text):
        names.add(m.strip().lower())
    for pat in EXTRACT_PATTERNS:
        for m in re.findall(pat, html_text, re.IGNORECASE):
            names.add(m.strip().lower())
    return names


def load_progress():
    """Load progress from disk, or start fresh."""
    if PROGRESS_FILE.exists():
        try:
            return json.loads(PROGRESS_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {
        "done_pages": {},       # domain -> set of page specs done
        "next_fixed_idx": {},   # domain -> index into fixed pages list
        "total_entries": 0,
        "rounds": 0,
    }


def save_progress(progress):
    """Save progress to disk."""
    # Convert sets to lists for JSON serialisation
    serializable = {}
    for k, v in progress.items():
        if isinstance(v, dict):
            serializable[k] = {kk: list(vv) if isinstance(vv, set) else vv
                              for kk, vv in v.items()}
        else:
            serializable[k] = v
    PROGRESS_FILE.write_text(json.dumps(serializable, indent=2),
                             encoding="utf-8")


def main():
    DB_PATH.mkdir(exist_ok=True)

    # Count existing entries in cookie/
    existing = list(DB_PATH.glob("*.json"))
    total_entries = len(existing)
    print(f"Starting with {total_entries} existing entries")

    if total_entries >= TARGET_ENTRIES:
        print(f"Already at target ({TARGET_ENTRIES}). Nothing to do.")
        return

    progress = load_progress()
    done_pages = {k: set(v) for k, v in progress.get("done_pages", {}).items()}

    # Build the domain work list
    domains = [
        # cookiesearch.org - paginated, 5179 pages total
        {
            "name": "cookiesearch.org",
            "base": "https://www.cookiesearch.org/cookies/",
            "type": "paginated",
            "pg_start": 2,   # page 1 already saved from earlier crawl
            "pg_end": 5179,
        },
        # cookiedatabase.org - fixed pages
        {
            "name": "cookiedatabase.org",
            "base": "https://cookiedatabase.org/",
            "type": "fixed",
            "pages": ["cookie", "cookies", "database"],
        },
        # cookie.is - single page
        {
            "name": "cookie.is",
            "base": "https://www.cookie.is/",
            "type": "single",
        },
        # kukie.io - single page
        {
            "name": "kukie.io",
            "base": "https://kukie.io/cookie-database",
            "type": "single",
        },
        # cookieconsent.com - single page
        {
            "name": "cookieconsent.com",
            "base": "https://www.cookieconsent.com/cookies",
            "type": "single",
        },
        # cookie-script.com - single page
        {
            "name": "cookie-script.com",
            "base": "https://cookie-script.com/cookie-scanner",
            "type": "single",
        },
        # cooki.fi - single page
        {
            "name": "cooki.fi",
            "base": "https://cooki.fi/cookies",
            "type": "single",
        },
        # freecookiedatabase.com - single page
        {
            "name": "freecookiedatabase.com",
            "base": "https://freecookiedatabase.com/cookie",
            "type": "single",
        },
    ]

    # Initialise per-domain progress
    domain_progress = {}
    for d in domains:
        name = d["name"]
        if name not in done_pages:
            done_pages[name] = set()
        domain_progress[name] = {
            "done": done_pages[name],
            "idx": progress.get("next_fixed_idx", {}).get(name, 0),
        }

    # Determine which domains still have work
    def remaining_pages(domain_name):
        d = next(x for x in domains if x["name"] == domain_name)
        dp = domain_progress[domain_name]
        if d["type"] == "paginated":
            for pg in range(d["pg_start"], d["pg_end"] + 1):
                if pg not in dp["done"]:
                    return True
        elif d["type"] == "fixed":
            if dp["idx"] < len(d["pages"]):
                return True
        elif d["type"] == "single":
            if "page1" not in dp["done"]:
                return True
        return False

    active = [d["name"] for d in domains if remaining_pages(d["name"])]
    print(f"Active domains: {active}")

    round_num = progress.get("rounds", 0)

    while total_entries < TARGET_ENTRIES and active:
        round_num += 1
        print(f"\n=== Round {round_num} ===")

        made_progress = False
        new_active = []

        for domain_name in active:
            if total_entries >= TARGET_ENTRIES:
                break

            d = next(x for x in domains if x["name"] == domain_name)
            dp = domain_progress[domain_name]

            # Get next page spec for this domain
            page_spec = None
            url = None

            if d["type"] == "paginated":
                for pg in range(d["pg_start"], d["pg_end"] + 1):
                    if pg not in dp["done"]:
                        page_spec = pg
                        url = f"{d['base']}?pg={pg}"
                        break
            elif d["type"] == "fixed":
                if dp["idx"] < len(d["pages"]):
                    page_spec = d["pages"][dp["idx"]]
                    dp["idx"] += 1
                    url = d["base"] + page_spec if not d["base"].endswith("/") else d["base"] + page_spec
            elif d["type"] == "single":
                if "page1" not in dp["done"]:
                    page_spec = "page1"
                    url = d["base"]

            if page_spec is None:
                continue

            # Fetch the page
            print(f"  {domain_name} pg:{page_spec}...", end="", flush=True)
            status, html, err = fetch_page(url)

            if status != 200 or html is None:
                print(f" fail ({err or status})", flush=True)
                time.sleep(REQUEST_DELAY)
                continue

            made_progress = True

            # Extract names
            names = extract_cookie_names(html)
            extracted = len(names)

            new_count = 0
            for name in sorted(names):
                if total_entries >= TARGET_ENTRIES:
                    break

                # Skip if already in DB
                fpath = DB_PATH / f"{cookie_id(name)}.json"
                if fpath.exists():
                    continue

                # Determine category by heuristic
                cat = "statistics"
                ln = name.lower()
                if "_ga" in ln: cat = "statistics"
                elif "_gcl" in ln: cat = "marketing"
                elif "_fbp" in ln: cat = "marketing"
                elif "consent" in ln: cat = "necessary"
                elif "ad_" in ln or "doubleclick" in ln: cat = "marketing"
                elif "session" in ln: cat = "necessary"
                elif "auth" in ln: cat = "necessary"
                elif "pixel" in ln: cat = "marketing"
                elif "utm" in ln: cat = "statistics"

                # Save entry
                entry = {
                    "category": cat,
                    "duration": "",
                    "id": cookie_id(name),
                    "name": name,
                    "party": "third",
                    "purpose": {"en": f"Cookie: {name}"},
                    "source": {"origin": "Round-robin crawl", "url": f"https://{domain_name}"},
                    "stored_in": "cookie",
                    "vendor": domain_name,
                    "verified": False,
                }
                fpath.write_text(json.dumps(entry, sort_keys=True, indent=2) + "\n",
                                 encoding="utf-8")
                total_entries += 1
                new_count += 1

            dp["done"].add(page_spec)

            if extracted > 0:
                print(f" +{new_count} new ({extracted} extracted)", flush=True)
            else:
                print(f" 0 new", flush=True)

            time.sleep(REQUEST_DELAY)

        progress["rounds"] = round_num
        progress["done_pages"] = done_pages
        progress["next_fixed_idx"] = {n: domain_progress[n]["idx"] for n in active}
        progress["total_entries"] = total_entries
        save_progress(progress)

        print(f"Round {round_num}: total entries = {total_entries}", flush=True)

        if not made_progress:
            print("No progress this round, breaking")
            break

    print(f"\n=== COMPLETE ===")
    print(f"Total entries: {total_entries}")
    print(f"Target: {TARGET_ENTRIES}")
    print(f"Remaining: {TARGET_ENTRIES - total_entries}")


if __name__ == "__main__":
    main()