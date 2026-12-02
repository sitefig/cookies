# CLAUDE.md

Guidance for Claude Code in this repository. Part of the Sitefig v3 workspace (`../CLAUDE.md`); decision of 2026-11-19, ticket 015 `QUESTION-015-cookie-category-source.md`.

## What this is

A public database of known cookies: one JSON file per cookie under `cookie/`, a Python checker and builder in `tools/cookies.py`, a GitHub Pages workflow. No UI. The format, the hash rule and the wildcard rule are in `README.md`; that file is the contract with the consumers (collector `src/cookie_db.rs`, dashboard, app, rust-mcp). Change `README.md` first, then the checker, then the consumers.

## Rules

- A third-party cookie is never category `necessary` (owner, 2026-11-19). The checker enforces it; never weaken the check. The collector enforces the same rule on the observed party.
- File id is sha256 of the lower-case name, wildcard `*` included, trailing only. Do not rename files by hand.
- Only what a source says. No invented names, durations or urls. An entry stays `verified: false` until a person opened `source.url`.
- No cookie values, no customer data, no secrets: the repository is public.
- No NULLs in the files (workspace rule): an unknown `duration` or `source.url` is an empty string, an inapplicable key is absent only if the README says so.
- Python is always `python3 -I`, standard library only. No formatter run over `cookie/`; write files with `dumps` from the tool.
- Run `python3 -I -m unittest discover -s tests` and `python3 -I tools/cookies.py check` before any commit. Commit only when asked. No remote exists yet; do not push.
- Prose: plain words, short sentences, no em dashes, absolute dates.
- `tools/import_ocd.py` (2026-12-02, ticket 187) imports the Open Cookie Database CSV as unverified entries; attribution is in `NOTICE.md`. It never overwrites a file. Rules of the import are in `README.md`.
