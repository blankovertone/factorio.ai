local p = game.entity_prototypes[a.name]
if not p then return fail('unknown') end
local w, h = p.tile_width, p.tile_height
if a.direction == 2 or a.direction == 6 then w, h = h, w end
if not inside(a.area, a.x, a.y, w, h) then return fail('outside the area') end
local direction = a.direction
-- In Factorio an inserter points to where it picks up. For us everything
-- points to where it delivers, just like a belt.
if p.type == 'inserter' then direction = (direction + 4) % 8 end
local position = {x = a.x + w / 2, y = a.y + h / 2}
for x = a.x, a.x + w - 1 do for y = a.y, a.y + h - 1 do
  if entity_at(x, y) then return fail('occupied') end
end end
if p.type == 'mining-drill' then
  local r = p.mining_drill_radius
  local n = surface.count_entities_filtered{type = 'resource',
    area = {{position.x - r, position.y - r}, {position.x + r, position.y + r}}}
  if n == 0 then return fail('no ore') end
end
if not surface.can_place_entity{name = a.name, position = position, direction = direction, force = force,
                                build_check_type = defines.build_check_type.manual} then
  return fail('blocked')
end
local e = surface.create_entity{name = a.name, position = position, direction = direction, force = force}
if not e then return fail('blocked') end
local result = {ok = true}
if p.type == 'mining-drill' or p.type == 'inserter' then result.output = tile(e.drop_position) end
if p.type == 'inserter' then result.input = tile(e.pickup_position) end
return result
