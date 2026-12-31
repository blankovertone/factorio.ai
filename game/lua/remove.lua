if not inside(a.area, a.x, a.y, 1, 1) then return fail('outside the area') end
local e = entity_at(a.x, a.y)
if not e then return fail('empty') end
e.destroy()
return {ok = true}
