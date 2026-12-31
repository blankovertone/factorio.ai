-- Eénmalig na het starten: geen neergestort schip en geen intro.
if remote.interfaces['freeplay'] then
  remote.call('freeplay', 'set_disable_crashsite', true)
  remote.call('freeplay', 'set_skip_intro', true)
end
return {ok = true, versie = game.active_mods.base}
