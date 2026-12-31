-- Alles wat op het veld staat, met inhoud en de reden waarom het stilstaat.
local g = a.gebied
local namen = {}
for k, v in pairs(defines.entity_status) do namen[v] = k end
local uit = {}
for _, e in pairs(f.find_entities_filtered{area = {{g.x, g.y}, {g.x + g.b, g.y + g.h}}, force = kracht}) do
  if e.type ~= 'character' then
    local x, y, b, h = hoek(e)
    local r = {naam = e.name, x = x, y = y, b = b, h = h, richting = e.direction, inhoud = {}}
    if e.type == 'inserter' then r.richting = (e.direction + 4) % 8 end
    if e.status then r.status = namen[e.status] end
    local function tel(inhoud)
      for item, n in pairs(inhoud) do r.inhoud[item] = (r.inhoud[item] or 0) + n end
    end
    if e.type == 'transport-belt' then
      tel(e.get_transport_line(1).get_contents()); tel(e.get_transport_line(2).get_contents())
    else
      for i = 1, e.get_max_inventory_index() do
        local v = e.get_inventory(i)
        if v then tel(v.get_contents()) end
      end
      if e.type == 'inserter' and e.held_stack.valid_for_read then tel{[e.held_stack.name] = e.held_stack.count} end
    end
    uit[#uit + 1] = r
  end
end
table.sort(uit, function(p, q) if p.y ~= q.y then return p.y < q.y end return p.x < q.x end)
return {ok = true, entiteiten = uit}
