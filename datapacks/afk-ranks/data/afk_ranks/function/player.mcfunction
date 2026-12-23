# One player, once per second. Executor: the player. Called by: second
# Position is stored in hundredths of a block and the view angles in tenths of a degree, so only real movement counts.

# A player who left and came back starts again from zero, even if they logged in where they logged out.
execute if score @s afk_ranks.left matches 1.. run scoreboard players set @s afk_ranks.idle 0
scoreboard players set @s afk_ranks.left 0

execute store result score #x afk_ranks.tmp run data get entity @s Pos[0] 100
execute store result score #y afk_ranks.tmp run data get entity @s Pos[1] 100
execute store result score #z afk_ranks.tmp run data get entity @s Pos[2] 100
execute store result score #yaw afk_ranks.tmp run data get entity @s Rotation[0] 10
execute store result score #pitch afk_ranks.tmp run data get entity @s Rotation[1] 10

# A player with no stored values yet (first second after joining) counts as having moved.
scoreboard players set #moved afk_ranks.tmp 0
execute unless score #x afk_ranks.tmp = @s afk_ranks.x run scoreboard players set #moved afk_ranks.tmp 1
execute unless score #y afk_ranks.tmp = @s afk_ranks.y run scoreboard players set #moved afk_ranks.tmp 1
execute unless score #z afk_ranks.tmp = @s afk_ranks.z run scoreboard players set #moved afk_ranks.tmp 1
execute unless score #yaw afk_ranks.tmp = @s afk_ranks.yaw run scoreboard players set #moved afk_ranks.tmp 1
execute unless score #pitch afk_ranks.tmp = @s afk_ranks.pitch run scoreboard players set #moved afk_ranks.tmp 1

scoreboard players operation @s afk_ranks.x = #x afk_ranks.tmp
scoreboard players operation @s afk_ranks.y = #y afk_ranks.tmp
scoreboard players operation @s afk_ranks.z = #z afk_ranks.tmp
scoreboard players operation @s afk_ranks.yaw = #yaw afk_ranks.tmp
scoreboard players operation @s afk_ranks.pitch = #pitch afk_ranks.tmp

execute if score #moved afk_ranks.tmp matches 1 run scoreboard players set @s afk_ranks.idle 0
execute if score #moved afk_ranks.tmp matches 0 run scoreboard players add @s afk_ranks.idle 1

function afk_ranks:ranks
