local p = game.entity_prototypes[a.name]
if not p then return fail('unknown') end
-- Ore, trees, enemies and players are entities too, but nobody builds those.
if not (p.is_building and p.items_to_place_this) then return fail('not a building') end
local w, h = p.tile_width, p.tile_height
if a.direction == 2 or a.direction == 6 then w, h = h, w end
if not inside(a.area, a.x, a.y, w, h) then return fail('outside the area') end
local ends = {entrance = 'input', exit = 'output'}
if a.underground and not (p.type == 'underground-belt' and ends[a.underground]) then
  return fail('invalid underground end')
end
local SIDES = {left = true, right = true}
for _, side in pairs{a.input_priority or 'left', a.output_priority or 'left'} do
  if not SIDES[side] then return fail('invalid priority') end
end
if (a.input_priority or a.output_priority) and p.type ~= 'splitter' then return fail('invalid priority') end
local direction = a.direction
-- In Factorio an inserter points to where it picks up. For us everything
-- points to where it delivers, just like a belt.
if p.type == 'inserter' then direction = (direction + 4) % 8 end
local position = {x = a.x + w / 2, y = a.y + h / 2}
local belt_end = p.type == 'underground-belt' and ends[a.underground or 'entrance'] or nil

-- What a player does without taking anything away first. Nil: not possible here.
-- With R a building turns and keeps what is in it; the game says what can turn
-- (not a chest, a furnace or an underground end). Placing over it swaps a belt
-- and an underground end.
local LINES = {['transport-belt'] = true, ['underground-belt'] = true}
local function replace(old)
  local x, y, old_w, old_h = top_left(old)
  if x ~= a.x or y ~= a.y or old_w ~= w or old_h ~= h then return end
  if old.name == a.name then
    if old.direction == direction then return end
    old.direction = direction
    return old.direction == direction and old or nil
  end
  if LINES[old.type] and LINES[p.type] then
    -- Without spill what lay on it is gone, as with remove. With spill the old
    -- belt itself would also lie on the ground, for free.
    return surface.create_entity{name = a.name, position = position, direction = direction, force = force,
                                 type = belt_end, fast_replace = true, spill = false}
  end
end
local e
for x = a.x, a.x + w - 1 do for y = a.y, a.y + h - 1 do
  local old = not e and entity_at(x, y)
  if old then
    e = replace(old)
    if not e then return fail('occupied') end
  end
end end

local function ore_problem()
  local r = p.mining_drill_radius
  local ores = surface.find_entities_filtered{type = 'resource',
    area = {{position.x - r, position.y - r}, {position.x + r, position.y + r}}}
  for _, e in pairs(ores) do
    -- A drill without a pipe connection cannot mine ore that needs a fluid.
    local needs_fluid = e.prototype.mineable_properties.required_fluid
    if p.resource_categories[e.prototype.resource_category] and not (needs_fluid and #p.fluidbox_prototypes == 0) then
      return nil
    end
  end
  return #ores == 0 and 'no ore' or 'wrong ore'
end
if not e and p.type == 'mining-drill' then
  local problem = ore_problem()
  if problem then return fail(problem) end
end

local function obstacle()
  if p.type == 'offshore-pump' then return 'not on a shore' end
  local area = {{a.x, a.y}, {a.x + w, a.y + h}}
  if surface.count_tiles_filtered{area = area, collision_mask = 'player-layer', limit = 1} > 0 then return 'water' end
  for _, kind in pairs{{'cliff', 'cliff'}, {'simple-entity', 'rock'}, {'tree', 'tree'}} do
    if surface.count_entities_filtered{area = area, type = kind[1], limit = 1} > 0 then return kind[2] end
  end
  return 'blocked'
end
if not e then
  if not surface.can_place_entity{name = a.name, position = position, direction = direction, force = force,
                                  build_check_type = defines.build_check_type.manual} then
    return fail(obstacle())
  end
  e = surface.create_entity{name = a.name, position = position, direction = direction, force = force, type = belt_end}
end
if not e then return fail('blocked') end
if p.type == 'splitter' then
  e.splitter_input_priority = a.input_priority or 'none'
  e.splitter_output_priority = a.output_priority or 'none'
end
local result = {ok = true}
if p.type == 'mining-drill' or p.type == 'inserter' then
  local output = tile(e.drop_position)
  -- A pumpjack "drops" inside itself: its oil leaves through a pipe.
  if not inside({x = a.x, y = a.y, w = w, h = h}, output.x, output.y, 1, 1) then result.output = output end
end
if p.type == 'inserter' then result.input = tile(e.pickup_position) end
return result
