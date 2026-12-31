local p = game.entity_prototypes[a.naam]
if not p then return fout('onbekend') end
local b, h = p.tile_width, p.tile_height
if a.richting == 2 or a.richting == 6 then b, h = h, b end
if not binnen(a.gebied, a.x, a.y, b, h) then return fout('buiten het veld') end
local richting = a.richting
-- In Factorio wijst een inserter naar waar hij pakt. Bij ons wijst alles
-- naar waar het heen gaat, net als een belt.
if p.type == 'inserter' then richting = (richting + 4) % 8 end
local plek = {x = a.x + b / 2, y = a.y + h / 2}
for x = a.x, a.x + b - 1 do for y = a.y, a.y + h - 1 do
  if op(x, y) then return fout('bezet') end
end end
if p.type == 'mining-drill' then
  local r = p.mining_drill_radius
  local n = f.count_entities_filtered{type = 'resource', area = {{plek.x - r, plek.y - r}, {plek.x + r, plek.y + r}}}
  if n == 0 then return fout('geen erts') end
end
if not f.can_place_entity{name = a.naam, position = plek, direction = richting, force = kracht,
                          build_check_type = defines.build_check_type.manual} then
  return fout('geblokkeerd')
end
local e = f.create_entity{name = a.naam, position = plek, direction = richting, force = kracht}
if not e then return fout('geblokkeerd') end
local uit = {ok = true}
if p.type == 'mining-drill' or p.type == 'inserter' then uit.uitvoer = tegel(e.drop_position) end
if p.type == 'inserter' then uit.invoer = tegel(e.pickup_position) end
return uit
