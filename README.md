# Sitefig cookie database

One JSON file per known cookie, served as static files by GitHub Pages. The collector reads the files from disk, the dashboard, the app and the MCP server read them over HTTPS. Suggested GitHub name: `sitefig/cookies`, so the base URL is `https://sitefig.github.io/cookies/` (a custom domain can replace it).

This repository is public on purpose. It holds cookie names, vendors and documented purposes only. It holds no customer data, no cookie values and no findings.

## File reference

The file for a cookie is `cookie/<id>.json`, where `id` is the SHA-256 (64 hex digits) of the lower-case cookie name, UTF-8.

A wildcard entry covers a family of names that share a prefix, such as `_ga_<measurement id>`. Its `name` ends in one `*` (`_ga_*`) and the `*` is part of the hashed text: `id = sha256("_ga_*")`. Only a trailing `*` is allowed, with at least 3 literal characters before it. Lookup of a real cookie name `N`:

1. Lower-case `N`, hash it, and fetch `cookie/<hash>.json`. A hit is an exact entry.
2. If there is no hit, compare `N` with the prefix entries in `index/all.json` (names ending in `*`) and take the longest matching prefix.
3. If neither matches, the cookie is unknown. A consumer never guesses a category for it.

`python3 -I tools/cookies.py find NAME` does exactly this and is the reference.

## Entry

```json
{
  "category": "statistics",
  "duration": "2 years",
  "id": "01e0f46f...",
  "name": "_ga_*",
  "party": "first",
  "purpose": {"en": "Persists session state, one cookie per measurement id."},
  "source": {"origin": "where the entry came from and when", "url": "https://vendor documentation or empty"},
  "stored_in": "cookie",
  "vendor": "Google",
  "verified": false
}
```

- `category`: `necessary`, `preferences`, `statistics` or `marketing`. These are the values of `cookies.site_category` in the collector.
- `party`: `first` or `third`, as set on the site that embeds the vendor's code. A third-party cookie is never `necessary`; the checker fails the build otherwise.
- `purpose`: text by language code. `en` is required; the other codes are the 23 app languages (`bg cs da de el es et fi fr ga hr hu it lt lv mt nl pl pt ro sk sl sv`). A missing language falls back to `en`.
- `duration`: as the source states it, empty when unknown.
- `source.origin` is always set; `source.url` is the vendor's own page and may be empty. `verified` is true only after a person opened `source.url` and confirmed name, purpose and duration; it needs a url.
- `stored_in`: `cookie`, `localStorage` or `sessionStorage`.

Files are canonical JSON: sorted keys, 2-space indent, UTF-8, one final newline.

## Index

`build` writes `dist/`:

- `dist/cookie/<id>.json`: the entry files.
- `dist/index/all.json`: every entry as `{id, name, vendor, category, party, verified}`, sorted by name. Prefix entries are in here.
- `dist/index/vendors.json`: `{vendor, slug, count}` per vendor.
- `dist/index/vendor/<slug>.json`: the entries of one vendor, same row shape as `all.json`.

## Commands

Python 3, standard library only, always with `-I`.

```
python3 -I tools/cookies.py check        validate every file
python3 -I tools/cookies.py build        check, then write dist/
python3 -I tools/cookies.py hash NAME    print the id of a name or pattern
python3 -I tools/cookies.py find NAME    resolve a real cookie name
python3 -I tools/site.py [--base URL]  after build: write the reference pages into dist/ (default base https://cookie-database.com)
python3 -I -m unittest discover -s tests
```

To add a cookie: pick the name, run `hash`, write `cookie/<id>.json` with `verified: false`, run `check`. The checker also rejects a file that is not canonical, so write it with `json.dumps(e, indent=2, sort_keys=True, ensure_ascii=False) + "\n"`.

## Where the first 63 entries came from

- 29 entries from `peerreview/standards/cookies/*.yaml` (ticket 187, written 2026-11-17 from vendor pages, not re-opened). Their urls are kept. That folder was removed on 2026-12-01 (recoverable from the peerreview git history); this project is the only cookie data. The categories `strictly_necessary` and `security` became `necessary`, `functional` became `preferences`, `analytics` `statistics`, `advertising` and `social` `marketing`.
- Names from the old Sitefig generation, found on 2026-11-19: `sitefig/wasp/CookieBlock/ext_data/known_cookies.json` (CookieBlock by Dino Bollinger, ETH Zurich, MIT licence). Only its global `name_match` list is used: the Cloudflare and consent platform names. Its per-site `domain_match` and `domain_regex` lists are login and account cookies of named sites and are not used. No other cookie list was found under `sitefig/` (robots_ecomm, audit-framework, robots_crawler, robots_extension, dashboard-views-held) or `scraper/`; `wasp/CookieBlock/ext_data/resources/top_names.txt` is a feature list of a classifier and has no categories.
- The collector's own short list (`category_of` in `sitefig-v3-collector/src/facts/storage.rs`, 2026-11-17).

Entries from the last two sources have no url; their purpose text was written on 2026-11-19 without opening a vendor page. All 63 are `verified: false`.

## Open Cookie Database import (ticket 187, 2026-12-02)

2,192 entries came from the Open Cookie Database (Apache-2.0, see `NOTICE.md`) with `python3 -I tools/import_ocd.py <csv> --write`. The CSV is `privacy-data/cookie-db-output/raw/open-cookie-database.csv` (2,288 rows). All are `verified: false` with an empty `source.url`. Rules of the import:

- Security maps to `necessary`, Personalization and Functional to `preferences`, Analytics to `statistics`.
- `party` is `third` when the row has a domain, else `first`. Nine Security rows with a domain are skipped, because a third-party cookie is never `necessary`.
- A row with Wildcard match 1 gets a trailing `*`. Five with fewer than 3 literal characters are skipped.
- Four names that appear twice with different categories are skipped. Names already in `cookie/` keep their entry.
- `vendor` is the data controller, or the platform when that is empty.

## Publishing

GitHub Pages deploys `dist/` on every push to `main` (`.github/workflows/pages.yml`). Cache headers cannot be changed on Pages, so a consumer that wants speed reads the files from disk (collector: `COOKIE_DB_DIR`).

## Reference site

`tools/site.py` writes one page per cookie (2,255), per vendor, per category and A to Z lists into `dist/`, next to the JSON. The site lives at https://cookie-database.com (owner, 2026-12-18); `dist/CNAME` carries the name for GitHub Pages. Links start at `/`, so it must be served from the root of the domain. A cookie page with a purpose under 30 characters is `noindex` and out of the sitemap. Checked with axe on 8 pages: no violations.
