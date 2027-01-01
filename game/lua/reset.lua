-- Clears the building area and lays down the ore patches. Labels in the area
-- disappear too.
local r = a.area
-- Check everything first: a half-finished reset would be a broken episode.
for _, p in pairs(a.ore) do
  local ore = game.entity_prototypes[p.name]
  if not ore or ore.type ~= 'resource' then return fail('unknown ore: ' .. p.name) end
  for _, n in pairs{p.x, p.y, p.w, p.h, p.amount} do
    if n % 1 ~= 0 then return fail('invalid ore: whole numbers only') end
  end
  if p.w < 1 or p.h < 1 or p.amount < 1 then return fail('invalid ore: size and amount start at 1') end
  if not inside(r, p.x, p.y, p.w, p.h) then return fail('ore outside the area') end
end
generate(surface, {r.x + r.w / 2, r.y + r.h / 2}, math.ceil(math.max(r.w, r.h) / 32) + 1)
local tiles = {}
for x = r.x, r.x + r.w - 1 do for y = r.y, r.y + r.h - 1 do
  tiles[#tiles + 1] = {name = 'grass-1', position = {x, y}}
end end
-- Water, trees, rocks and cliffs just outside go as well: a cliff at the edge sticks out,
-- and every server has another world. Buildings there stay, they can be somebody else's.
for _, tile in pairs(surface.find_tiles_filtered{area = box(r, MARGIN), collision_mask = 'player-layer'}) do
  tiles[#tiles + 1] = {name = 'grass-1', position = tile.position}
end
surface.set_tiles(tiles)
for _, e in pairs(surface.find_entities_filtered{area = box(r, MARGIN), type = {'tree', 'simple-entity', 'cliff'}, force = 'neutral'}) do
  if e.valid then e.destroy() end
end
for _, e in pairs(surface.find_entities_filtered{area = box(r)}) do
  if e.valid and e.type ~= 'character' then e.destroy() end
end
remove_ground_items(r)
surface.destroy_decoratives{area = box(r)}
surface.clear_pollution()
-- Only the labels in here: another area on the same server keeps its own.
for _, id in pairs(rendering.get_all_ids()) do
  local at = rendering.get_target(id).position
  if rendering.get_surface(id) == surface and at and inside(r, at.x, at.y, 0, 0) then rendering.destroy(id) end
end
for _, p in pairs(a.ore) do
  for x = p.x, p.x + p.w - 1 do for y = p.y, p.y + p.h - 1 do
    put_ore(p.name, {x + 0.5, y + 0.5}, p.amount)
  end end
end
return {ok = true}
