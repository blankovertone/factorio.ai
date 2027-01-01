-- Puts something in the way on the grass field, to practise with.
if not inside(a.area, a.x, a.y, 1, 1) then return fail('outside the area') end
local position = {x = a.x + 0.5, y = a.y + 0.5}
if a.kind == 'water' then
  -- Water destroys what is on the tile, so there may be nothing, not even ore.
  if is_water(a.x, a.y) or #on_tile(a.x, a.y) > 0 then return fail('occupied') end
  surface.set_tiles({{name = 'water', position = {a.x, a.y}}}, false)  -- false: leave the tiles around it alone
  return {ok = true}
end
if a.kind == 'assembler' then
  -- Of the force of trees and cliffs: then nothing takes it for one of our buildings.
  if not inside(a.area, a.x, a.y, 3, 3) then return fail('outside the area') end
  local what = {name = 'assembling-machine-1', position = {a.x + 1.5, a.y + 1.5}, force = 'neutral'}
  if not surface.can_place_entity(what) then return fail('occupied') end
  surface.create_entity(what).minable = false  -- also for somebody who plays along
  return {ok = true}
end
local name = ({tree = 'tree-01', cliff = 'cliff'})[a.kind]
if not name then return fail('unknown') end
local runs = (a.direction == 2 or a.direction == 6) and 'west-to-east' or 'north-to-south'
if not surface.can_place_entity{name = name, position = position, cliff_orientation = runs} then return fail('occupied') end
local e = surface.create_entity{name = name, position = position, cliff_orientation = runs}
if not e then return fail('blocked') end
-- The game moves a cliff to its grid; then it may miss the tile asked for.
if #on_tile(a.x, a.y, e.type) == 0 then
  e.destroy()
  return fail('off the cliff grid')
end
return {ok = true}
