-- Freezes time and lets exactly `ticks` ticks pass (0 = only freeze).
game.tick_paused = true
game.speed = a.speed
if a.ticks > 0 then game.ticks_to_run = a.ticks end
return {ok = true}
