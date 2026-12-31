local e = op(a.x, a.y)
if not e then return fout('leeg') end
e.destroy()
return {ok = true}
