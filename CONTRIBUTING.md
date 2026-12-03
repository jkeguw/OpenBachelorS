# Contributing

Thank you for helping. Please read this before you open a pull request. A Chinese reading copy is in [CONTRIBUTING.zh.md](CONTRIBUTING.zh.md); this English file is the reference.

## How this branch works

`release/bundle` is a generated release branch. Launcher 0.1.35 and later sync the OBS server runtime and its assets from it. The maintainers build every commit: the runtime directories (`src/openbachelors`, `conf`, `data`, `link`, `res`) are projected from a private development branch, and the asset files and the two manifests are added on top. Its history only moves forward.

Pull requests are therefore never merged into this branch. The flow is:

1. Contributors have no push access, so a pull request is the only way in. Fork this repository, branch from the current `release/bundle`, and open a pull request against `release/bundle`.
2. A maintainer reviews it. We may ask for changes, or take only part of it.
3. Once accepted, we port the change into the development branch ourselves. There it goes through an independent review, our regression checks and a startup trial of the release.
4. It ships with the next `release/bundle` publish. The publish commit message links your pull request, and we close the pull request with a link to that commit.

Because we port changes by hand, the code that ships may differ from your diff, and the commit is not authored under your name. Your credit is the link to your pull request.

## What belongs here

- In scope: the OBS server runtime, that is `src/openbachelors`, `conf`, `data`, `link` and `res`.
- Not in this repository: the Android launcher and the game client. Report problems with them as issues.
- Fixes that are not specific to this fork belong upstream, in [pfyy/OpenBachelorS](https://github.com/pfyy/OpenBachelorS).
- Do not edit `obs-release.json`, `assets-release.json` or the asset directories (top-level directories whose names start with a digit). The maintainers generate them when publishing.

### Assets

Space is limited: every asset stays in Git history for good, every launcher APK carries the full asset set, and devices download it. If a change needs a new asset, do not commit it. Describe it in the pull request instead:

- its path, size and SHA-256;
- its source (the official manifest, the CDN, or another named source);
- its consumer: the client request or the server code that reads it.

We do not carry an asset that the current client already ships with the same path and bytes, unless the server itself has to read it.

## Requirements for a change

### Scope and style

- One topic per pull request, with the smallest diff that does it. No unrelated refactoring or reformatting.
- Match the module you change and its neighbours: naming, type hints, imports, and how routes and save data are organised. Reuse existing helpers and data structures.
- Python sources are UTF-8 with LF line endings. Code, identifiers and comments are in English; pull request text may be in English or Chinese.
- Keep comments short. Add a docstring only where callers need a contract that the signature cannot show, and an inline comment only for a non-obvious reason.
- No new third-party dependencies. The launcher ships a fixed Python environment (`dependencySet` in `obs-release.json`), so a new import fails on devices. If you think one is needed, ask in an issue first.

### Design boundary

- This is a local, single-player server. Cover real inputs and their edge cases, such as insufficient balance, repeated submits, failed saves and reloads. Hardening against malicious clients is out of scope.
- Handle the errors you expect where they happen, and let the rest propagate to the request handler so they are logged. Never swallow an exception.

### Client versions and data

- Do not pin a feature to a client or resource version. Work from the current version's data (`conf/version.json`, the resource manifest and the game tables) plus this project's own data. If something cannot be derived or validated for the current version, skip that item and report why: log it, and expose it through `GET /admin/api/overlays` where it applies. Never guess, and do not add a feature-wide switch keyed on a version string.
- Changes the official server makes at a fixed time, such as a pool rotation or a shop refresh, are not scheduled locally by time.
- Keep objective data apart from ours. `res/` holds data unpacked from the client. Everything else, such as values from an official notice, maintainer decisions, inferences and generated data, goes in `data/*.json` or in code, with its source recorded next to it (see the `provenance` field in `data/opening_enemy_fixed_encounters.json`).
- Static tables from community dumps can be stale or in an old layout for a new client version. When sources disagree, the client's own bundles win. Say in the pull request which source you used.

### Local features

Behaviour that differs from the official server on purpose, for example the shop selling every skin, is a local feature. Label it as one in the pull request and keep it apart from code that reproduces official behaviour. Derive what it covers from the current client tables, not from hand-kept per-version lists.

### Save data

Player saves must survive updates. If your change alters the shape of stored data, add a migration: append a new function to the end of `OPENING_PROFILE_MIGRATIONS` in `src/openbachelors/util/opening_migrations.py`. Never edit, reorder or remove an existing entry. Migrations only go forward: older releases do not support a migrated save, so a mistake is fixed by another migration.

## Verification

We prove changes by running them. Your pull request description should state:

- the client version and launcher version you tested with, or how you ran the server;
- what you did and what you saw: commands or in-game steps, with their results;
- for a change the client shows, how it behaves in the game.

Tests are welcome as evidence, but we do not ship new test files. We use them during review and remove them before the change lands.

## Do not include

Saves with personal data, account or device identifiers, credentials, tokens, `.env` files, logs, APKs, or game files the change does not need.

## Reporting a problem

Open an issue with:

- the launcher version and, if you know it, the `release/bundle` commit it runs;
- the game client version;
- the steps to reproduce, what you expected and what happened;
- the relevant log lines, with personal data removed.
