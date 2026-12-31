local e = entity_at(a.x, a.y)
if not e then return fail('empty') end
e.destroy()
return {ok = true}
