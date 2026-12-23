# Removes everything the pack created. Run it once before deleting the pack or disabling it with /datapack disable,
# otherwise the next /reload creates it all again:  /function afk_ranks:uninstall

schedule clear afk_ranks:second

scoreboard players set #setup afk_ranks.tmp 2
function afk_ranks:ranks

scoreboard objectives remove afk_ranks.cfg
scoreboard objectives remove afk_ranks.x
scoreboard objectives remove afk_ranks.y
scoreboard objectives remove afk_ranks.z
scoreboard objectives remove afk_ranks.yaw
scoreboard objectives remove afk_ranks.pitch
scoreboard objectives remove afk_ranks.idle
scoreboard objectives remove afk_ranks.tmp
scoreboard objectives remove afk_ranks.left
