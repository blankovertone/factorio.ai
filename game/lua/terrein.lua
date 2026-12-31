local g = a.gebied
local letters = {['iron-ore'] = 'i', ['copper-ore'] = 'k', coal = 'c', stone = 's', ['uranium-ore'] = 'u', ['crude-oil'] = 'o'}
local grond, erts = {}, {}
for y = 1, g.h do
  grond[y], erts[y] = {}, {}
  for x = 1, g.b do
    local t = f.get_tile(g.x + x - 1, g.y + y - 1)
    grond[y][x] = t.collides_with('player-layer') and '~' or '.'
    erts[y][x] = '.'
  end
end
for _, e in pairs(f.find_entities_filtered{area = {{g.x, g.y}, {g.x + g.b, g.y + g.h}}}) do
  if e.type == 'resource' then
    local x, y = math.floor(e.position.x) - g.x + 1, math.floor(e.position.y) - g.y + 1
    if erts[y] and erts[y][x] then erts[y][x] = letters[e.name] or '?' end
  elseif e.type ~= 'character' and e.prototype.collision_mask['object-layer'] then
    local v = e.bounding_box
    local teken = e.force == kracht and '#' or 'T'
    for y = math.floor(v.left_top.y), math.ceil(v.right_bottom.y) - 1 do
      for x = math.floor(v.left_top.x), math.ceil(v.right_bottom.x) - 1 do
        local rij = grond[y - g.y + 1]
        if rij and rij[x - g.x + 1] then rij[x - g.x + 1] = teken end
      end
    end
  end
end
for y = 1, g.h do grond[y], erts[y] = table.concat(grond[y]), table.concat(erts[y]) end
return {ok = true, grond = grond, erts = erts}
