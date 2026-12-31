-- Every ore tile in the area with its exact amount, row by row.
local ores = {}
for _, e in pairs(surface.find_entities_filtered{area = box(a.area), type = 'resource'}) do
  local p = tile(e.position)
  -- An oil field is wider than its tile and may stick in from outside.
  if inside(a.area, p.x, p.y, 1, 1) then
    ores[#ores + 1] = {name = e.name, x = p.x, y = p.y, amount = e.amount}
  end
end
table.sort(ores, function(p, q) if p.y ~= q.y then return p.y < q.y end return p.x < q.x end)
return {ok = true, found = ores}
