if not game.item_prototypes[a.item] then return fout('onbekend') end
local e = op(a.x, a.y)
if not e then return fout('leeg') end
local n = e.insert{name = a.item, count = a.aantal}
if n == 0 then return fout('past niet') end
return {ok = true, aantal = n}
