local r = a.area
local letters = {['iron-ore'] = 'i', ['copper-ore'] = 'c', coal = 'k', stone = 's', ['uranium-ore'] = 'u', ['crude-oil'] = 'o'}
-- `blocked` does not depend on what something is called: 1 is where nothing can be
-- built and nothing can be taken away either. Later worlds have more than water.
local REMOVABLE = {}
for _, kind in pairs(NATURE) do REMOVABLE[kind] = true end
local ground, ore, blocked = {}, {}, {}
for y = 1, r.h do
  ground[y], ore[y], blocked[y] = {}, {}, {}
  for x = 1, r.w do
    ground[y][x] = is_water(r.x + x - 1, r.y + y - 1) and '~' or '.'
    ore[y][x] = '.'
    blocked[y][x] = ground[y][x] == '~' and '1' or '0'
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
        local here = row and row[x - r.x + 1]
        -- A tree on a cliff can go, the cliff cannot: the cliff is what counts.
        if (here == '.' or here == 'T') and #on_tile(x, y, 'cliff') > 0 then
          row[x - r.x + 1] = 'C'
          blocked[y - r.y + 1][x - r.x + 1] = '1'
        end
      end
    end
  elseif e.type ~= 'character' and e.prototype.collision_mask['object-layer'] then
    local box = e.bounding_box
    local mark = e.force == force and '#' or is_not_ours(e) and 'B' or 'T'
    for y = math.floor(box.left_top.y), math.ceil(box.right_bottom.y) - 1 do
      for x = math.floor(box.left_top.x), math.ceil(box.right_bottom.x) - 1 do
        local row = ground[y - r.y + 1]
        if row and row[x - r.x + 1] and row[x - r.x + 1] ~= 'C' then
          row[x - r.x + 1] = mark
          if mark ~= '#' and not REMOVABLE[e.type] then blocked[y - r.y + 1][x - r.x + 1] = '1' end
        end
      end
    end
  end
end
for y = 1, r.h do
  ground[y], ore[y], blocked[y] = table.concat(ground[y]), table.concat(ore[y]), table.concat(blocked[y])
end
return {ok = true, ground = ground, ore = ore, blocked = blocked}
