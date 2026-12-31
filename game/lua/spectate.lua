-- Everyone connected becomes a spectator: free to move, unable to touch.
local n = 0
for _, p in pairs(game.connected_players) do
  if p.controller_type ~= defines.controllers.spectator then
    local character = p.character
    p.set_controller{type = defines.controllers.spectator}
    if character and character.valid then character.destroy() end
  end
  p.teleport({a.x, a.y}, surface)
  n = n + 1
end
return {ok = true, count = n}
