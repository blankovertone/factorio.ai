-- Maakt het bouwveld leeg en legt de ertsvelden neer.
local g = a.gebied
local vak = {{g.x, g.y}, {g.x + g.b, g.y + g.h}}
f.request_to_generate_chunks({g.x + g.b / 2, g.y + g.h / 2}, math.ceil(math.max(g.b, g.h) / 32) + 1)
f.force_generate_chunk_requests()
local tegels = {}
for x = g.x, g.x + g.b - 1 do for y = g.y, g.y + g.h - 1 do
  tegels[#tegels + 1] = {name = 'grass-1', position = {x, y}}
end end
f.set_tiles(tegels)
for _, e in pairs(f.find_entities_filtered{area = vak}) do
  if e.valid and e.type ~= 'character' then e.destroy() end
end
f.destroy_decoratives{area = vak}
for _, v in pairs(a.erts) do
  if not binnen(g, v.x, v.y, v.b, v.h) then return fout('erts buiten het veld') end
  for x = v.x, v.x + v.b - 1 do for y = v.y, v.y + v.h - 1 do
    f.create_entity{name = v.soort, position = {x + 0.5, y + 0.5}, amount = v.aantal}
  end end
end
return {ok = true}
