local p = game.entity_prototypes[a.name]
if not p or not p.belt_speed then return fail('not a belt: ' .. a.name) end
return {ok = true, speed = p.belt_speed, reach = p.max_underground_distance}
