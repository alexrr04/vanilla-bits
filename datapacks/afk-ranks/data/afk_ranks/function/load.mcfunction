# Runs on server start and on /reload: creates the scoreboards, reads the settings, creates the gray teams and
# (re)starts the once-per-second check. Called by: minecraft:load

scoreboard objectives add afk_ranks.cfg dummy
scoreboard objectives add afk_ranks.x dummy
scoreboard objectives add afk_ranks.y dummy
scoreboard objectives add afk_ranks.z dummy
scoreboard objectives add afk_ranks.yaw dummy
scoreboard objectives add afk_ranks.pitch dummy
scoreboard objectives add afk_ranks.idle dummy
scoreboard objectives add afk_ranks.tmp dummy
scoreboard objectives add afk_ranks.left minecraft.custom:minecraft.leave_game

function afk_ranks:config

# Setup pass: create the gray twin of every rank team listed in ranks.mcfunction.
scoreboard players set #setup afk_ranks.tmp 1
function afk_ranks:ranks
scoreboard players set #setup afk_ranks.tmp 0

schedule function afk_ranks:second 1s replace
