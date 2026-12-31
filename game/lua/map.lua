-- Makes sure the map with this seed exists and returns the iron ore closest to
-- the starting point. The first time it also keeps a copy of all ore on a
-- second surface, so clear.lua can put mined ore back.
local radius = 224
if not original then
  local settings = game.surfaces['nauvis'].map_gen_settings
  settings.seed = a.seed
  surface = surface or game.create_surface(a.surface, settings)
  generate(surface, {0, 0}, radius / 32)
end
local iron, distance
-- Look at the copy if there is one: on the map itself the nearest ore may be
-- mined already.
for _, e in pairs((original or surface).find_entities_filtered{name = 'iron-ore', area = {{-radius, -radius}, {radius, radius}}}) do
  local d = e.position.x ^ 2 + e.position.y ^ 2
  if not distance or d < distance then iron, distance = e.position, d end
end
if not iron then return fail('no iron ore nearby') end
if not original then
  -- The edge of the area must exist too when the ore is far away.
  local chunks = math.ceil(a.size / 64) + 1
  generate(surface, iron, chunks)
  original = game.create_surface(original_name, {default_enable_all_autoplace_controls = false})
  generate(original, {0, 0}, radius / 32)
  generate(original, iron, chunks)
  for _, e in pairs(original.find_entities()) do e.destroy() end
  surface.clone_entities{entities = surface.find_entities_filtered{type = 'resource'},
                         destination_offset = {0, 0}, destination_surface = original}
end
return {ok = true, x = math.floor(iron.x), y = math.floor(iron.y)}
