local r = a.area
local letters = {['iron-ore'] = 'i', ['copper-ore'] = 'c', coal = 'k', stone = 's', ['uranium-ore'] = 'u', ['crude-oil'] = 'o'}
local ground, ore = {}, {}
for y = 1, r.h do
  ground[y], ore[y] = {}, {}
  for x = 1, r.w do
    local t = surface.get_tile(r.x + x - 1, r.y + y - 1)
    ground[y][x] = t.collides_with('player-layer') and '~' or '.'
    ore[y][x] = '.'
  end
end
for _, e in pairs(surface.find_entities_filtered{area = {{r.x, r.y}, {r.x + r.w, r.y + r.h}}}) do
  if e.type == 'resource' then
    local x, y = math.floor(e.position.x) - r.x + 1, math.floor(e.position.y) - r.y + 1
    if ore[y] and ore[y][x] then ore[y][x] = letters[e.name] or '?' end
  elseif e.type == 'cliff' then
    -- Cliffs stand at an angle and their box does not say so. So ask the game
    -- for each tile around it.
    local b = e.bounding_box
    for y = math.floor(b.left_top.y) - 1, math.ceil(b.right_bottom.y) do
      for x = math.floor(b.left_top.x) - 1, math.ceil(b.right_bottom.x) do
        local row = ground[y - r.y + 1]
        if row and row[x - r.x + 1] == '.'
           and surface.count_entities_filtered{area = {{x, y}, {x + 1, y + 1}}, type = 'cliff', limit = 1} > 0 then
          row[x - r.x + 1] = 'T'
        end
      end
    end
  elseif e.type ~= 'character' and e.prototype.collision_mask['object-layer'] then
    local box = e.bounding_box
    local mark = e.force == force and '#' or 'T'
    for y = math.floor(box.left_top.y), math.ceil(box.right_bottom.y) - 1 do
      for x = math.floor(box.left_top.x), math.ceil(box.right_bottom.x) - 1 do
        local row = ground[y - r.y + 1]
        if row and row[x - r.x + 1] then row[x - r.x + 1] = mark end
      end
    end
  end
end
for y = 1, r.h do ground[y], ore[y] = table.concat(ground[y]), table.concat(ore[y]) end
return {ok = true, ground = ground, ore = ore}
