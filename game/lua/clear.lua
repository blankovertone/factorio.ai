local r = a.area
for _, e in pairs(surface.find_entities_filtered{area = {{r.x, r.y}, {r.x + r.w, r.y + r.h}}, force = force}) do
  if e.valid and e.type ~= 'character' then e.destroy() end
end
return {ok = true}
