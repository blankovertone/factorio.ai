-- Clears the building area and lays down the ore patches.
local r = a.area
local box = {{r.x, r.y}, {r.x + r.w, r.y + r.h}}
surface.request_to_generate_chunks({r.x + r.w / 2, r.y + r.h / 2}, math.ceil(math.max(r.w, r.h) / 32) + 1)
surface.force_generate_chunk_requests()
local tiles = {}
for x = r.x, r.x + r.w - 1 do for y = r.y, r.y + r.h - 1 do
  tiles[#tiles + 1] = {name = 'grass-1', position = {x, y}}
end end
surface.set_tiles(tiles)
for _, e in pairs(surface.find_entities_filtered{area = box}) do
  if e.valid and e.type ~= 'character' then e.destroy() end
end
surface.destroy_decoratives{area = box}
for _, p in pairs(a.ore) do
  if not inside(r, p.x, p.y, p.w, p.h) then return fail('ore outside the area') end
  for x = p.x, p.x + p.w - 1 do for y = p.y, p.y + p.h - 1 do
    surface.create_entity{name = p.name, position = {x + 0.5, y + 0.5}, amount = p.amount}
  end end
end
return {ok = true}
