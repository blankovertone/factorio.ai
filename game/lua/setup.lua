-- Once after the start: no crashed ship and no intro.
if remote.interfaces['freeplay'] then
  remote.call('freeplay', 'set_disable_crashsite', true)
  remote.call('freeplay', 'set_skip_intro', true)
end
if not a.as_is then
  -- Before this research a furnace even refuses iron plates. The technology and
  -- not only its recipe: then the game is in a state a player can be in too.
  game.forces.player.technologies['steel-processing'].researched = true
  -- In a real game there are no splitters or undergrounds before this one.
  game.forces.player.technologies['logistics'].researched = true
  game.tick_paused = true
  game.ticks_to_run = 0
end
return {ok = true, version = game.active_mods.base}
