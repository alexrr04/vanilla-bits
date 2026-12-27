# vanilla-bits

Small Minecraft datapacks and resource packs that work on plain vanilla: no mods, nothing to install on the client.
Datapacks run on the server (or in a single-player world), resource packs are offered to players by the server.

## Packs

| Pack | Kind | Minecraft | What it does | Latest release |
|---|---|---|---|---|
| [afk-ranks](datapacks/afk-ranks) | Datapack | <!-- mc:afk-ranks -->26.3 to 26.4.1<!-- /mc:afk-ranks --> | Turns the rank tag of an idle player gray, keeping the rank | [Releases](../../releases?q=afk-ranks) |

## Using a pack

Every pack is published as a zip on the [Releases](../../releases) page, with a `.sha256` file next to it. The release
tag is `<pack>-v<version>`, for example `afk-ranks-v1.0.0`.

- **Datapack, single player or a server you run by hand:** put the zip in `<world>/datapacks/` and run `/reload`.
- **Datapack with the [itzg/minecraft-server](https://github.com/itzg/docker-minecraft-server) image:** list the
  release URL of the zip in `DATAPACKS`. Pin the exact version so an update is always a deliberate change.
- **Resource pack:** host the zip and set `resource-pack` and `resource-pack-sha1` in `server.properties`, or load it
  in the client's resource pack screen.

Each pack has its own README with what it needs (scoreboard or team names it expects). The **Minecraft** column above
and the first lines of each pack README tell you which versions it supports (what its `pack.mcmeta` accepts) and which
the ones it was tested on; the same line is at the top of every release's notes.

## Repository layout

```text
datapacks/<name>/        a datapack: pack.mcmeta, data/, VERSION, MINECRAFT, README.md, CHANGELOG.md
resourcepacks/<name>/    a resource pack: pack.mcmeta, assets/, VERSION, MINECRAFT, README.md, CHANGELOG.md
tools/packs.py           checks and builds the packs (Python standard library only)
tools/mc_formats.json    pack format of every Minecraft release, to turn formats into versions
tests/                   unit tests of tools/packs.py
```

Pack names are unique across both folders, because the release tag only contains the name.

## Versions and releases

Every pack has its own `VERSION` (`X.Y.Z`) and a `## X.Y.Z` section in its `CHANGELOG.md`. Bump patch for fixes, minor
for new behaviour that keeps working configs working, major when a server has to change something.

- Feature branches go by pull request into `develop`.
- A **release** is a branch `release/<pack>-<version>` cut from `develop` and opened as a pull request into `main`
  (a fix for a released version uses `hotfix/<name>` from `main`). Never from `develop` itself: CI (`source-branch`)
  only accepts `release/*` and `hotfix/*`. CI (`version-bump`) also fails the pull request if the shipped files of a
  pack (`pack.mcmeta`, `pack.png`, `data/`, `assets/`) changed without a higher `VERSION`.
- When it merges, the `Release` workflow builds the zips and publishes one GitHub release per pack version that does not
  exist yet. Nobody creates tags by hand. A second pull request `main` -> `develop` then brings the release commits back.

## Minecraft versions

A pack supports the releases whose pack format is between `min_format` and `max_format` in its `pack.mcmeta`, and the
file `MINECRAFT` (one `tested: 26.3` line per version) says which versions it was actually tried on, so "declared" and "tested" are two
separate claims. The README texts are generated, so they cannot drift. After a new Minecraft release:

```bash
python3 tools/update_mc_formats.py   # adds the new release to tools/mc_formats.json
python3 tools/packs.py support       # which versions each pack covers now
python3 tools/packs.py readme        # rewrites the generated README text
```

`python3 tools/packs.py support --json` prints the same for other tools, for example an update watcher.

## Development

```bash
python3 -m unittest discover -s tests    # tests of the tooling
python3 tools/packs.py check             # every pack is valid, Minecraft support text up to date
python3 tools/packs.py build --out dist  # builds dist/<name>-v<version>.zip and its .sha256
pre-commit run --all-files               # yamllint and file hygiene
```

## License

[MIT](LICENSE). Each zip includes a copy of the license.
