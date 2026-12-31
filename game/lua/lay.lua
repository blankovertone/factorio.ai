-- Lays a piece of a real map in the area, with a strip around it: machines at the
-- edge reach a bit further. Everything that was there disappears.
if not surface then
  surface = game.create_surface(a.surface, {width = 128, height = 128, default_enable_all_autoplace_controls = false,
                                            cliff_settings = {richness = 0}})
end
local r = a.area
generate(surface, {r.x + r.w / 2, r.y + r.h / 2}, math.ceil(math.max(r.w, r.h) / 64) + 1)
for _, e in pairs(surface.find_entities_filtered{area = box(r, 2 * MARGIN)}) do
  if e.valid and e.type ~= 'character' then e.destroy() end
end
surface.clear_pollution()
local WATER = {w = 'water', d = 'deepwater', g = 'water-green', e = 'deepwater-green'}
local tiles = {}
for y, row in ipairs(a.water) do
  for x = 1, #row do
    tiles[#tiles + 1] = {name = WATER[row:sub(x, x)] or 'grass-1', position = {r.x - MARGIN + x - 1, r.y - MARGIN + y - 1}}
  end
end
surface.set_tiles(tiles, false)  -- false: no smoothing of the shore
surface.destroy_decoratives{area = box(r, MARGIN)}
for _, id in pairs(rendering.get_all_ids()) do
  if rendering.get_surface(id) == surface then rendering.destroy(id) end
end
for _, o in ipairs(a.ores) do put_ore(o[1], {r.x + o[2], r.y + o[3]}, o[4]) end
for _, t in ipairs(a.things) do
  local e = surface.create_entity{name = t[1], position = {r.x + t[2], r.y + t[3]}, cliff_orientation = t[4]}
  if not e then return fail('could not put back ' .. t[1]) end
end
return {ok = true}
