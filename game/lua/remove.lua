if not inside(a.area, a.x, a.y, 1, 1) then return fail('outside the area') end
local e = entity_at(a.x, a.y)
if not e then
  -- Trees can overlap: take the one closest to the middle of the tile.
  local distance
  for _, found in pairs(on_tile(a.x, a.y, NATURE)) do
    local d = (found.position.x - a.x - 0.5) ^ 2 + (found.position.y - a.y - 0.5) ^ 2
    if not distance or d < distance then e, distance = found, d end
  end
end
if e then
  e.destroy()
  return {ok = true}
end
if #on_tile(a.x, a.y, 'cliff') > 0 then return fail('cliff') end
for _, found in pairs(on_tile(a.x, a.y)) do
  if is_not_ours(found) then return fail('not yours') end
end
return fail(is_water(a.x, a.y) and 'water' or 'empty')
