-- Zet de tijd stil en laat precies `ticks` ticks lopen (0 = alleen stilzetten).
game.tick_paused = true
game.speed = a.snelheid
if a.ticks > 0 then game.ticks_to_run = a.ticks end
return {ok = true}
