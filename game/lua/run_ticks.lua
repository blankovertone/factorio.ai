-- Freezes time and lets exactly `ticks` ticks pass (0 = only freeze).
game.tick_paused = true
game.speed = a.speed
-- Also when 0: an interrupted run may have left ticks that still have to pass.
game.ticks_to_run = a.ticks
return {ok = true}
