local g = a.gebied
for _, e in pairs(f.find_entities_filtered{area = {{g.x, g.y}, {g.x + g.b, g.y + g.h}}, force = kracht}) do
  if e.valid and e.type ~= 'character' then e.destroy() end
end
return {ok = true}
