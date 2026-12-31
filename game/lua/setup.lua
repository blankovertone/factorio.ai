-- Once after the start: no crashed ship and no intro.
if remote.interfaces['freeplay'] then
  remote.call('freeplay', 'set_disable_crashsite', true)
  remote.call('freeplay', 'set_skip_intro', true)
end
if not a.as_is then
  game.tick_paused = true
  game.ticks_to_run = 0
end
return {ok = true, version = game.active_mods.base}
