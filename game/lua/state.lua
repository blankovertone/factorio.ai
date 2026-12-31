-- Everything in the area, with its contents and the reason why it is idle.
-- Fields that make no sense for an entity are left out: a chest has no fuel.
local status_names = {}
for k, v in pairs(defines.entity_status) do status_names[v] = k end
local BELTS = {['transport-belt'] = true, ['underground-belt'] = true, splitter = true}

local function add(total, contents)
  for name, n in pairs(contents) do total[name] = (total[name] or 0) + n end
end

-- Lines come in pairs, also on a splitter and below the ground: the odd ones
-- are the left lane, seen in the direction of travel.
local function read_belt(e, item)
  item.lanes = {left = {}, right = {}}
  for i = 1, e.get_max_transport_line_index() do
    local contents = e.get_transport_line(i).get_contents()
    add(item.lanes[i % 2 == 1 and 'left' or 'right'], contents)
    add(item.contents, contents)
  end
end

local function read_machine(e, item)
  for i = 1, e.get_max_inventory_index() do
    local inventory = e.get_inventory(i)
    if inventory then add(item.contents, inventory.get_contents()) end
  end
  if e.type == 'inserter' and e.held_stack.valid_for_read then
    add(item.contents, {[e.held_stack.name] = e.held_stack.count})
  end
  local burner = e.burner
  if burner then
    item.fuel = burner.inventory.get_contents()
    local burning = burner.currently_burning
    if burning then item.burning = {item = burning.name, joules = burner.remaining_burning_fuel} end
  end
  if CRAFTS[e.type] then
    item.input = e.get_inventory(defines.inventory.assembling_machine_input).get_contents()
    item.output = output_inventory(e).get_contents()
    local recipe = e.get_recipe()
    if recipe then item.recipe, item.progress = recipe.name, e.crafting_progress end
  elseif e.type == 'lab' then
    item.input = e.get_inventory(defines.inventory.lab_input).get_contents()
  end
  local fluids = e.get_fluid_contents()
  if next(fluids) then item.fluids = fluids end
end

local entities = {}
for _, e in pairs(surface.find_entities_filtered{area = box(a.area), force = force}) do
  if e.type ~= 'character' then
    local x, y, w, h = top_left(e)
    local item = {name = e.name, x = x, y = y, w = w, h = h, direction = e.direction, contents = {}}
    if e.type == 'inserter' then item.direction = (e.direction + 4) % 8 end
    if e.type == 'underground-belt' then
      item.underground = e.belt_to_ground_type == 'input' and 'entrance' or 'exit'
    end
    if e.type == 'splitter' then
      for _, side in pairs{'input_priority', 'output_priority'} do
        local first = e['splitter_' .. side]
        if first ~= 'none' then item[side] = first end
      end
    end
    if e.status then item.status = status_names[e.status] end
    if BELTS[e.type] then read_belt(e, item) else read_machine(e, item) end
    entities[#entities + 1] = item
  end
end
table.sort(entities, function(p, q) if p.y ~= q.y then return p.y < q.y end return p.x < q.x end)
return {ok = true, entities = entities}
