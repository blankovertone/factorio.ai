-- The inserters that take from the building on this tile, and how many of this
-- item each one has in its hand right now.
local hands = {}
local from = entity_at(a.x, a.y)
for _, e in pairs(surface.find_entities_filtered{area = box(a.area), type = 'inserter', force = force}) do
  local p = tile(e.pickup_position)
  if from and entity_at(p.x, p.y) == from then
    local held = e.held_stack
    hands[#hands + 1] = held.valid_for_read and held.name == a.item and held.count or 0
  end
end
return {ok = true, hands = hands}
