-- Everything in the area, with its contents and the reason why it is idle.
local r = a.area
local status_names = {}
for k, v in pairs(defines.entity_status) do status_names[v] = k end
local entities = {}
for _, e in pairs(surface.find_entities_filtered{area = {{r.x, r.y}, {r.x + r.w, r.y + r.h}}, force = force}) do
  if e.type ~= 'character' then
    local x, y, w, h = top_left(e)
    local item = {name = e.name, x = x, y = y, w = w, h = h, direction = e.direction, contents = {}}
    if e.type == 'inserter' then item.direction = (e.direction + 4) % 8 end
    if e.type == 'underground-belt' then
      item.underground = e.belt_to_ground_type == 'input' and 'entrance' or 'exit'
    end
    if e.status then item.status = status_names[e.status] end
    local function add(contents)
      for name, n in pairs(contents) do item.contents[name] = (item.contents[name] or 0) + n end
    end
    if e.type == 'transport-belt' then
      add(e.get_transport_line(1).get_contents()); add(e.get_transport_line(2).get_contents())
    else
      for i = 1, e.get_max_inventory_index() do
        local inventory = e.get_inventory(i)
        if inventory then add(inventory.get_contents()) end
      end
      if e.type == 'inserter' and e.held_stack.valid_for_read then add{[e.held_stack.name] = e.held_stack.count} end
    end
    entities[#entities + 1] = item
  end
end
table.sort(entities, function(p, q) if p.y ~= q.y then return p.y < q.y end return p.x < q.x end)
return {ok = true, entities = entities}
