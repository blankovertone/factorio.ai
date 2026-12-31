if not game.item_prototypes[a.item] then return fail('unknown') end
local e = entity_at(a.x, a.y)
if not e then return fail('empty') end
local n = e.insert{name = a.item, count = a.count}
if n == 0 then return fail('does not fit') end
return {ok = true, count = n}
