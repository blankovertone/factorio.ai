-- Free machines for measurements only, never for a learning task: an endless
-- supply of items, a drain for them, and power. A loader moves a full belt in
-- or out of a chest, which no inserter can. `x`, `y` is the belt tile that the
-- supply fills or the drain empties; the machines stand outside that tile.
local STEP = {[0] = {0, -1}, [2] = {1, 0}, [4] = {0, 1}, [6] = {-1, 0}}
local function put(options)
  options.force = force
  local e = surface.create_entity(options)
  if not e then error('the rig does not fit at ' .. options.position[1] .. ', ' .. options.position[2]) end
  return e
end

if a.kind == 'power' then
  local e = put{name = 'electric-energy-interface', position = {a.x + 1, a.y + 1}}
  e.electric_buffer_size, e.power_production, e.power_usage = 1e10, 1e9, 0
  e.energy = 1e10
  return {ok = true}
end

if a.kind == 'void' then
  put{name = 'infinity-chest', position = {a.x + 0.5, a.y + 0.5}}.remove_unfiltered_items = true
  return {ok = true}
end
if a.kind == 'stock' then
  local e = put{name = 'infinity-chest', position = {a.x + 0.5, a.y + 0.5}}
  e.set_infinity_container_filter(1, {name = a.item, count = 100, mode = 'exactly', index = 1})
  return {ok = true}
end
if a.kind == 'fuel' then
  -- A piece in the fire and one in the slot: more does not fit.
  local count, joules = 0, game.item_prototypes[a.item].fuel_value
  for _, e in pairs(surface.find_entities_filtered{area = box(a.area), force = force}) do
    if e.burner then
      e.burner.inventory.clear()
      e.burner.inventory.insert{name = a.item, count = 1}
      e.burner.currently_burning = a.item
      e.burner.remaining_burning_fuel = joules
      count = count + 1
    end
  end
  return {ok = true, count = count}
end

local step = STEP[a.direction]
-- Against the current for a supply, along with it for a drain.
local away = a.kind == 'supply' and -1 or 1
local function tiles_away(n) return {a.x + 0.5 + step[1] * away * n, a.y + 0.5 + step[2] * away * n} end
put{name = 'loader', position = tiles_away(1.5), direction = a.direction,
    type = a.kind == 'supply' and 'output' or 'input'}
local chest = put{name = a.kind == 'count' and 'steel-chest' or 'infinity-chest', position = tiles_away(3)}
if a.kind == 'supply' then
  chest.set_infinity_container_filter(1, {name = a.item, count = 1000, mode = 'exactly', index = 1})
elseif a.kind == 'drain' then
  chest.remove_unfiltered_items = true
end
return {ok = true, x = math.floor(chest.position.x), y = math.floor(chest.position.y)}
