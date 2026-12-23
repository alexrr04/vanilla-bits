# One line per rank team on your server. `base` is the name of the team players are normally in, `tag` is the text of
# its prefix, written without the brackets. The gray copy of the team is called afk_<base>; its prefix is "[<tag>] ",
# bold and gray, so it must read like the prefix of the base team. Edit this file, then run /reload.
#
# Called by: load (setup pass, creates the gray teams), player (every second, moves the player between the two) and
# uninstall.

function afk_ranks:rank {base:"admin",tag:"ADMIN"}
function afk_ranks:rank {base:"mod",tag:"MOD"}
function afk_ranks:rank {base:"miembro",tag:"MIEMBRO"}
