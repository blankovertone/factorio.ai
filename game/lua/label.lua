-- Text on the ground, for whoever is watching. reset.lua removes it.
rendering.draw_text{text = a.text, surface = surface, target = {a.x, a.y}, color = {1, 1, 1}, scale = 1.5}
return {ok = true}
