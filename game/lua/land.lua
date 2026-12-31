-- Opens a real map as the game generates it, and lists what lies on it in a
-- square around the starting point. World.generated() throws the map away again.
local settings = game.surfaces['nauvis'].map_gen_settings
settings.seed = a.seed
surface = surface or game.create_surface(a.surface, settings)
local r = a.area
-- One chunk more: trees and cliffs just outside can stick in.
generate(surface, {r.x + r.w / 2, r.y + r.h / 2}, math.ceil(r.w / 64) + 1)
remove_trees_on_ore()
local LETTERS = {water = 'w', deepwater = 'd', ['water-green'] = 'g', ['deepwater-green'] = 'e'}
local water = {}
for y = 0, r.h - 1 do
  local row = {}
  for x = 0, r.w - 1 do
    local wet = is_water(r.x + x, r.y + y)
    row[x + 1] = wet and (LETTERS[surface.get_tile(r.x + x, r.y + y).name] or 'w') or '.'
  end
  water[y + 1] = table.concat(row)
end
local ores, things = {}, {}
for _, e in pairs(surface.find_entities_filtered{area = box(r)}) do
  local found = {e.name, e.position.x - r.x, e.position.y - r.y}
  if e.type == 'resource' then
    found[4] = e.amount
    ores[#ores + 1] = found
  elseif e.type == 'cliff' or e.type == 'tree' or e.type == 'simple-entity' then
    if e.type == 'cliff' then found[4] = e.cliff_orientation end
    things[#things + 1] = found
  end
end
local function by_place(p, q)
  if p[3] ~= q[3] then return p[3] < q[3] end
  if p[2] ~= q[2] then return p[2] < q[2] end
  return p[1] < q[1]
end
table.sort(ores, by_place)
table.sort(things, by_place)
return {ok = true, water = water, ores = ores, things = things}
