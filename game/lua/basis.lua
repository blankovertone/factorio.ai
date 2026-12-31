-- Gedeelde hulpfuncties. Wordt vóór elk ander bestand geplakt; `a` zijn de
-- argumenten uit Python. Er blijft niets achter in het spel, zodat een speler
-- die meekijkt nooit een andere toestand heeft dan de server.
-- Elke kaart is een eigen 'surface' op dezelfde server.
local f = game.surfaces[a.vlak]
local kracht = game.forces.player

-- Posities zijn altijd de tegel linksboven van een entiteit.
local function hoek(e)
  local b, h = e.prototype.tile_width, e.prototype.tile_height
  if e.direction == 2 or e.direction == 6 then b, h = h, b end
  return math.floor(e.position.x - b / 2 + 0.5), math.floor(e.position.y - h / 2 + 0.5), b, h
end
local function tegel(p) return {x = math.floor(p.x), y = math.floor(p.y)} end
local function op(x, y)
  for _, e in pairs(f.find_entities_filtered{area = {{x + 0.1, y + 0.1}, {x + 0.9, y + 0.9}}, force = kracht}) do
    if e.type ~= 'character' then return e end
  end
end
local function fout(reden) return {ok = false, reden = reden} end
local function binnen(g, x, y, b, h)
  return x >= g.x and y >= g.y and x + b <= g.x + g.b and y + h <= g.y + g.h
end
