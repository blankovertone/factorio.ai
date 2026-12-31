-- Makes sure the map with this seed exists and returns the area around the ore
-- of the asked kind that is closest to the starting point. The first time it also keeps a copy of all ore, and of the
-- trees and rocks in the area, on a second surface, so clear.lua can put them back.
local kind = game.entity_prototypes[a.resource]
if not kind or kind.type ~= 'resource' then return fail('unknown resource: ' .. a.resource) end
local radius = 224
if not original then
  local settings = game.surfaces['nauvis'].map_gen_settings
  settings.seed = a.seed
  surface = surface or game.create_surface(a.surface, settings)
  generate(surface, {0, 0}, radius / 32)
end
local nearest, distance
-- Look at the copy if there is one: on the map itself the nearest ore may be
-- mined already.
for _, e in pairs((original or surface).find_entities_filtered{name = a.resource, area = {{-radius, -radius}, {radius, radius}}}) do
  local d = e.position.x ^ 2 + e.position.y ^ 2
  if not distance or d < distance then nearest, distance = e.position, d end
end
if not nearest then return fail('no ' .. a.resource .. ' nearby') end
local half = math.floor(a.size / 2)
local area = {x = math.floor(nearest.x) - half, y = math.floor(nearest.y) - half, w = a.size, h = a.size}
if not original then
  -- The edge of the area must exist too when the ore is far away.
  local chunks = math.ceil(a.size / 64) + 1
  generate(surface, nearest, chunks)
  -- The game removes a tree on which ore lands with a chance of 70 to 80%, and
  -- those dice depend on everything the server did before. Remove the few that
  -- are left as well, or the same number would not give the same map.
  for _, ore in pairs(surface.find_entities_filtered{type = 'resource'}) do
    local b = ore.bounding_box
    local tiles = {{math.floor(b.left_top.x) + 0.01, math.floor(b.left_top.y) + 0.01},
                   {math.ceil(b.right_bottom.x) - 0.01, math.ceil(b.right_bottom.y) - 0.01}}
    for _, tree in pairs(surface.find_entities_filtered{area = tiles, type = 'tree'}) do tree.destroy() end
  end
  original = game.create_surface(original_name, {default_enable_all_autoplace_controls = false})
  generate(original, {0, 0}, radius / 32)
  generate(original, nearest, chunks)
  for _, e in pairs(original.find_entities()) do e.destroy() end
  local nature = surface.find_entities_filtered{area = box(area, MARGIN), type = NATURE}
  for _, found in pairs{surface.find_entities_filtered{type = 'resource'}, nature} do
    if #found > 0 then
      surface.clone_entities{entities = found, destination_offset = {0, 0}, destination_surface = original}
    end
  end
end
return {ok = true, x = area.x, y = area.y}
