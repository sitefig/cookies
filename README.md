# Cookie database

What a cookie does, who sets it and how long it lasts: one JSON file per cookie, plus a website and a CSV for people who prefer a spreadsheet.

**Website: https://cookie-database.com**

2,255 cookies, 335 vendors, four categories (necessary, preferences, statistics, marketing). Free to use under Apache-2.0.

## What you get for each cookie

| Field | Where it comes from |
|---|---|
| Cookie name, vendor, category, purpose, party type, expiration duration, reference sources | Copied from the entry's source |
| Risk level and risk reasoning | Our rule, applied the same way to every cookie (see below) |
| Data classification, expiration type, consent category, how to remove | Derived from the fields above by a fixed rule |
| Vendor website, privacy policy link | Only where a person opened the page and it matched the vendor (1,605 and 1,502 cookies) |
| Prevalence, technical purpose | Empty for now. They stay empty until we measure or collect them. |

Almost no entry has been checked by a person. Every entry says where it came from, and `verified` is `false` until someone opened the source page and confirmed the name, purpose and duration.

## Use the data

Look up one cookie. The file name is the SHA-256 of the lower-case name:

```
curl https://cookie-database.com/detail/$(printf '_ga' | tr 'A-Z' 'a-z' | sha256sum | cut -d' ' -f1).json
```

Download everything:

- [`/export/cookies.csv`](https://cookie-database.com/export/cookies.csv): one row per cookie, 19 columns.
- [`/export/cookies.json`](https://cookie-database.com/export/cookies.json): the same, with provenance per record.
- [`/index/all.json`](https://cookie-database.com/index/all.json): a short row per cookie (name, vendor, category, party, verified).
- `/index/vendors.json` and `/index/vendor/<slug>.json`: the same by vendor.

The files are static and served with `access-control-allow-origin: *`, so a browser can read them. GitHub Pages caches for a short fixed time. If you need speed, clone the repository and read `cookie/` from disk.

To resolve a real cookie name against the database, including families like `_ga_*`, use the reference tool:

```
python3 -I tools/cookies.py find _ga_ABC123
```

An unknown cookie stays unknown. No consumer should guess a category for it.

## How the risk level is set

Points: marketing 3, statistics 1, preferences 0, necessary 0. Third-party adds 2. Lasting a year or more adds 2, a month or more adds 1. Five points or more is high, 2 to 4 is medium, 0 or 1 is low. It is a rating by one fixed rule, not a legal finding. Consent follows the category: necessary cookies are exempt when strictly necessary (Directive 2002/58/EC, Article 5(3)), all others need consent first. A third-party cookie is never listed as necessary.

## Sources and licence

Most entries come from the [Open Cookie Database](https://github.com/jkwakman/Open-Cookie-Database) (Apache-2.0). The rest come from vendor documentation and CookieBlock (MIT). Attribution is in [`NOTICE.md`](NOTICE.md) and the history is in [`docs/provenance.md`](docs/provenance.md). This repository is under the [Apache License 2.0](LICENSE).

We did not copy databases whose terms or `robots.txt` forbid it.

## Fix a cookie or add one

Open an issue naming the cookie, what is wrong and a link to the vendor's own page. Or send a pull request:

1. Run `python3 -I tools/cookies.py hash NAME` to get the file id.
2. Write `cookie/<id>.json` (format below) with `verified: false`.
3. Run `python3 -I tools/cookies.py check` and the tests.

The repository holds names, vendors and documented purposes only. Never add cookie values, personal data or customer data.

## File format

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

## Build it yourself

Python 3, standard library only, always with `-I`.

```
python3 -I tools/cookies.py check        validate every file
python3 -I tools/cookies.py build        check, then write dist/ (JSON and indexes)
python3 -I tools/cookies.py hash NAME    print the id of a name or pattern
python3 -I tools/cookies.py find NAME    resolve a real cookie name
python3 -I tools/site.py                 write the website into dist/
python3 -I -m unittest discover -s tests
```

GitHub Pages publishes `dist/` on every push to `main` (`.github/workflows/pages.yml`). Pages are plain HTML with one stylesheet and no script. A cookie page with a purpose under 30 characters is marked `noindex` and left out of the sitemap. The site must be served from the root of a domain, because links start at `/`.

To add vendor links, edit `tools/vendors.json`. Add a URL only after opening the page.

## Made by

[sus.bot](https://sus.bot), a website audit tool that checks which cookies a site sets. Not affiliated with the Open Cookie Database.
