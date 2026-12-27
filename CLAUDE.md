# CLAUDE.md

Collection of vanilla-compatible Minecraft datapacks and resource packs (no mods, nothing to install on the client),
public and shared between servers. Read `README.md` first. The repository is public: never commit secrets, hostnames,
IPs, player names or anything specific to one server.

## Rules

- A pack lives in `datapacks/<name>/` or `resourcepacks/<name>/` with `pack.mcmeta`, `data/` (or `assets/`), `VERSION`,
  `MINECRAFT`, `README.md` and `CHANGELOG.md`. Names are lowercase with dashes and unique across both folders.
- Packs must be generic: anything a server may want to change (team names, thresholds, colours) is configuration at the
  top of the pack, documented in its README, never hard-coded for one server.
- Own namespace per pack (`data/<pack-name>/`), and all scoreboards, teams and tags created by a pack start with its
  name, so packs never collide with each other or with Vanilla Tweaks.
- Supported Minecraft versions: `pack.mcmeta` declares `min_format` and `max_format` (the range the pack accepts) and
  `MINECRAFT` has one `tested: <version>` line per version it was really tried on. `tools/mc_formats.json` translates
  formats into releases; after a new Minecraft release run `python3 tools/update_mc_formats.py`. The text in the pack
  README (between the `minecraft:start`/`end` comments) and the root README column are generated: run
  `python3 tools/packs.py readme`, never edit them by hand. `packs.py support --json` is the machine-readable form
  (for the Minecraft update watcher). Widening `max_format` changes a shipped file, so it needs a version bump.
- Any change to the shipped files of a pack (`pack.mcmeta`, `pack.png`, `data/`, `assets/`) bumps that pack's `VERSION`
  and adds a `## X.Y.Z` section to its `CHANGELOG.md`. The release PR fails CI otherwise.
- Never create tags or releases by hand; the `Release` workflow does it from `main`.
- Never commit built zips (`dist/` is ignored).

## Checks

- `python3 -m unittest discover -s tests`, `python3 tools/packs.py check` and `pre-commit run --all-files`.
- CI is `lint-test` (yamllint, markdownlint, tests, pack check and build), plus `version-bump` and `source-branch`
  on pull requests into `main`. The generic jobs come from `alexrr04/workflows` (pinned to `@v1`).
- YAML uses 4-space indentation and lines up to 120 characters (`.yamllint.yml`).

## Git workflow

- Branches: `main` (released), `develop` (integration), feature branches off `develop`.
- Before a new branch: `git fetch --prune` and fast-forward local `develop` and `main`, then branch from `develop`.
- PRs into `develop` from feature branches. PRs into `main` only from a `release/*` branch cut from `develop`
  (name it `release/<pack>-<version>`, for example `release/afk-ranks-1.0.0`) or from `hotfix/*`; never from `develop`
  itself (enforced in CI by `source-branch`). Merge release PRs with a merge commit.
- Never push to `main` or `develop`; the owner reviews and merges. Open PRs with `--reviewer alexrr04`.
- After a release, `sync-develop` opens a PR `main` -> `develop`; merge it with a merge commit, not squash.
