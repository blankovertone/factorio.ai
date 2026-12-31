-- Items lying loose on the ground in the area, row by row.
local items = {}
for _, e in pairs(surface.find_entities_filtered{area = box(a.area), type = 'item-entity'}) do
  local p = tile(e.position)
  items[#items + 1] = {name = e.stack.name, x = p.x, y = p.y, count = e.stack.count}
end
table.sort(items, function(p, q)
  if p.y ~= q.y then return p.y < q.y end
  if p.x ~= q.x then return p.x < q.x end
  return p.name < q.name
end)
return {ok = true, found = items}
