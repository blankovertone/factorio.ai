local item = game.item_prototypes[a.item]
if not item then return fail('unknown') end
if not inside(a.area, a.x, a.y, 1, 1) then return fail('outside the area') end
local e = entity_at(a.x, a.y)
if not e then return fail('empty') end

-- Nothing went in. Is there just no room, or does this never belong here?
local function has_a_place_for_it()
  if e.type == 'container' or e.type == 'logistic-container' then return true end
  if e.burner and item.fuel_category and e.burner.fuel_categories[item.fuel_category] then return true end
  local output = output_inventory(e)
  for i = 1, e.get_max_inventory_index() do
    local inventory = e.get_inventory(i)
    if inventory and not (output and output.index == i) and inventory.get_item_count(a.item) > 0 then return true end
  end
  return false
end
local n = e.insert{name = a.item, count = a.count}
if n == 0 then return fail(has_a_place_for_it() and 'full' or 'not accepted') end
return {ok = true, count = n, reason = n < a.count and 'full' or nil}
