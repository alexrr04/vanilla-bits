# Every second. Called by: load (first run), itself (schedule)

schedule function afk_ranks:second 1s replace

execute as @a run function afk_ranks:player
