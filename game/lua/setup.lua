-- Once after the start: no crashed ship and no intro.
if remote.interfaces['freeplay'] then
  remote.call('freeplay', 'set_disable_crashsite', true)
  remote.call('freeplay', 'set_skip_intro', true)
end
return {ok = true, version = game.active_mods.base}
