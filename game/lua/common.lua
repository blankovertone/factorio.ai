-- Shared helpers, prepended to every other file; `a` holds the arguments from
-- Python. Nothing stays behind in the game, so a player who is watching never
-- has a different state than the server.
-- Every map is its own surface on the same server.
local surface = game.surfaces[a.surface]
local force = game.forces.player

-- Positions are always the top-left tile of an entity.
local function top_left(e)
  local w, h = e.prototype.tile_width, e.prototype.tile_height
  if e.direction == 2 or e.direction == 6 then w, h = h, w end
  return math.floor(e.position.x - w / 2 + 0.5), math.floor(e.position.y - h / 2 + 0.5), w, h
end
local function tile(p) return {x = math.floor(p.x), y = math.floor(p.y)} end
local function entity_at(x, y)
  for _, e in pairs(surface.find_entities_filtered{area = {{x + 0.1, y + 0.1}, {x + 0.9, y + 0.9}}, force = force}) do
    if e.type ~= 'character' then return e end
  end
end
local function fail(reason) return {ok = false, reason = reason} end
local function inside(area, x, y, w, h)
  return x >= area.x and y >= area.y and x + w <= area.x + area.w and y + h <= area.y + area.h
end
