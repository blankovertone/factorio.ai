-- The items disappear: there is no player yet who could carry them.
if not inside(a.area, a.x, a.y, 1, 1) then return fail('outside the area') end
local e = entity_at(a.x, a.y)
if not e or (e.type ~= 'container' and e.type ~= 'logistic-container') then return fail('no chest') end
local inventory = e.get_inventory(defines.inventory.chest)
local count = 0
for _, n in pairs(inventory.get_contents()) do count = count + n end
if count == 0 then return fail('nothing in it') end
inventory.clear()
return {ok = true, count = count}
