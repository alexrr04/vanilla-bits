# Macro, one rank. Arguments: base (team name), tag (prefix text). Executor: the player (not used in the setup pass).
# Called by: ranks

# Setup pass: create the gray twin and give it the same prefix as the rank team, in gray.
$execute if score #setup afk_ranks.tmp matches 1 run team add afk_$(base)
$execute if score #setup afk_ranks.tmp matches 1 run team modify afk_$(base) prefix {"text":"[$(tag)] ","color":"gray","bold":true}

# Idle long enough: move the player to the gray twin of their team. Moved again: back to the rank team.
$execute if score #setup afk_ranks.tmp matches 0 if entity @s[team=$(base)] if score @s afk_ranks.idle >= #threshold afk_ranks.cfg run team join afk_$(base) @s
$execute if score #setup afk_ranks.tmp matches 0 if entity @s[team=afk_$(base)] if score @s afk_ranks.idle < #threshold afk_ranks.cfg run team join $(base) @s

# Uninstall pass: put everybody in the gray twin back into the rank team and remove the twin.
$execute if score #setup afk_ranks.tmp matches 2 run team join $(base) @a[team=afk_$(base)]
$execute if score #setup afk_ranks.tmp matches 2 run team remove afk_$(base)
