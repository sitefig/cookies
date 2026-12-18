# Where the entries came from

History of the data in this repository, kept out of the README. Paths such as `peerreview/` and `sitefig-v3-collector/` belong to the Sitefig workspace and are not in this repository.

## The first 63 entries

- 29 entries from `peerreview/standards/cookies/*.yaml` (ticket 187, written 2026-11-17 from vendor pages, not re-opened). Their urls are kept. That folder was removed on 2026-12-01 (recoverable from the peerreview git history); this project is the only cookie data. The categories `strictly_necessary` and `security` became `necessary`, `functional` became `preferences`, `analytics` `statistics`, `advertising` and `social` `marketing`.
- Names from the old Sitefig generation, found on 2026-11-19: `sitefig/wasp/CookieBlock/ext_data/known_cookies.json` (CookieBlock by Dino Bollinger, ETH Zurich, MIT licence). Only its global `name_match` list is used: the Cloudflare and consent platform names. Its per-site `domain_match` and `domain_regex` lists are login and account cookies of named sites and are not used. No other cookie list was found under `sitefig/` (robots_ecomm, audit-framework, robots_crawler, robots_extension, dashboard-views-held) or `scraper/`; `wasp/CookieBlock/ext_data/resources/top_names.txt` is a feature list of a classifier and has no categories.
- The collector's own short list (`category_of` in `sitefig-v3-collector/src/facts/storage.rs`, 2026-11-17).

Entries from the last two sources have no url; their purpose text was written on 2026-11-19 without opening a vendor page. All 63 are `verified: false`.

## Open Cookie Database import (2026-12-02)

2,192 entries came from the Open Cookie Database (Apache-2.0, see `NOTICE.md`) with `python3 -I tools/import_ocd.py <csv> --write`. The CSV is `privacy-data/cookie-db-output/raw/open-cookie-database.csv` (2,288 rows). All are `verified: false` with an empty `source.url`. Rules of the import:

- Security maps to `necessary`, Personalization and Functional to `preferences`, Analytics to `statistics`.
- `party` is `third` when the row has a domain, else `first`. Nine Security rows with a domain are skipped, because a third-party cookie is never `necessary`.
- A row with Wildcard match 1 gets a trailing `*`. Five with fewer than 3 literal characters are skipped.
- Four names that appear twice with different categories are skipped. Names already in `cookie/` keep their entry.
- `vendor` is the data controller, or the platform when that is empty.
