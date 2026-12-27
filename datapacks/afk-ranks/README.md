# afk-ranks

Turns the rank tag of an idle player gray, so everybody can see who is away. A player who has not moved or turned
for 3 minutes goes from `[MIEMBRO]` (green) to `[MIEMBRO]` (gray) in the tab list, above their head and in chat, and
back to green the moment they move. The name itself is not touched, and neither is the colour of the locator bar dot.

Vanilla only: no mods, nothing to install on the client.

<!-- minecraft:start -->
**Minecraft:** 26.3 to 26.4.1 (data pack format 121 to 129), tested on 26.3, 26.4 and 26.4.1.
<!-- minecraft:end -->

## How it works

Rank tags are team prefixes. A player can only be in one team, so this pack does not put idle players into a single
"AFK" team (that would remove their rank, which is what the Vanilla Tweaks AFK Display pack does). Instead it creates a
gray twin of every rank team, `afk_<team>`, with the same prefix text, and swaps the player between the two:

1. Once per second the pack compares each player's position (to 1/100 of a block) and view angles (to 1/10 of a degree)
   with the previous second. Any change resets the player's idle counter.
2. When the counter reaches the threshold, a player in `miembro` joins `afk_miembro`, and likewise for the other ranks.
3. When they move again, they join `miembro` again. The twin's name says which rank to return to, so nothing is stored.

Players who are not in one of the listed teams are left alone. A player who logs out and in again starts from zero.

## Requirements

- The rank teams must already exist and have the players in them (this pack does not create or fill them).
- The prefix of each rank team must match what you write in `ranks.mcfunction`, because the pack cannot read it.
- The versions above are what `pack.mcmeta` accepts (like the Vanilla Tweaks packs, so newer versions do not show the
  "made for another version" warning); "tested on" is the version it was actually tried on. Test a newer version before
  relying on it.

## Settings

Edit the files, then run `/reload`.

- `data/afk_ranks/function/config.mcfunction`: `#threshold`, seconds without moving before a player counts as AFK
  (default 180).
- `data/afk_ranks/function/ranks.mcfunction`: one line per rank team. The default lists `admin`, `mod` and `miembro` with
  the tags `ADMIN`, `MOD` and `MIEMBRO`. Change the names and the tag texts to your teams. The gray copy is bold and
  gray; if your tags use another style, change the `team modify ... prefix` line in `rank.mcfunction`.

Changing the settings means editing the pack, so keep your edited copy in your own repository or server config.

## Install

Download `afk-ranks-v<version>.zip` from the [Releases](../../../../releases) page and put it in
`<world>/datapacks/`, then run `/reload`. With the itzg/minecraft-server image, list the release URL in `DATAPACKS`.
Check with `/datapack list` and `/team list`.

## Uninstall

Run `/function afk_ranks:uninstall` first (it moves everybody back to their rank team and removes the gray teams and
the scoreboards), then `/datapack disable` the pack or delete the zip.

## Test it

Without editing any file, set the threshold for the running server with
`/scoreboard players set #threshold afk_ranks.cfg 10`, stand still for 10 seconds and look at the tab list: the tag
must be gray. Move: it must turn back at once. `/reload` puts the value from `config.mcfunction` (180) back.
