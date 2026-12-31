-- Which building hands items to which, as the game itself connects them. Each
-- link is {from x, from y, to x, to y}, the top-left tiles of both. Fuel that an
-- inserter puts in a drill or in another inserter is no link: it goes no further.
local links = {}
local TAKES = {['transport-belt'] = true, ['underground-belt'] = true, splitter = true, container = true,
               ['logistic-container'] = true, furnace = true, ['assembling-machine'] = true, lab = true}
local function link(from, to)
  if not (from and to) then return end
  local x1, y1 = top_left(from)
  local x2, y2 = top_left(to)
  if inside(a.area, x1, y1, 1, 1) and inside(a.area, x2, y2, 1, 1) then links[#links + 1] = {x1, y1, x2, y2} end
end
local function at(position)
  local p = tile(position)
  local e = entity_at(p.x, p.y)
  return e and TAKES[e.type] and e or nil
end
for _, e in pairs(surface.find_entities_filtered{area = box(a.area), force = force}) do
  if e.type == 'mining-drill' then
    link(e, at(e.drop_position))
  elseif e.type == 'inserter' then
    link(at(e.pickup_position), e)
    link(e, at(e.drop_position))
  elseif e.type == 'transport-belt' or e.type == 'underground-belt' or e.type == 'splitter' then
    for _, to in pairs(e.belt_neighbours.outputs) do link(e, to) end
    if e.type == 'underground-belt' and e.belt_to_ground_type == 'input' then link(e, e.neighbours) end
  end
end
return {ok = true, links = links}
