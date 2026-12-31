-- Iedereen die verbonden is wordt toeschouwer: vrij bewegen, niets aanraken.
local n = 0
for _, p in pairs(game.connected_players) do
  if p.controller_type ~= defines.controllers.spectator then
    local lijf = p.character
    p.set_controller{type = defines.controllers.spectator}
    if lijf and lijf.valid then lijf.destroy() end
    p.teleport({a.x, a.y}, f)
  end
  n = n + 1
end
return {ok = true, aantal = n}
