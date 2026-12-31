-- Creates a real map with this seed (if it does not exist yet) and finds the
-- iron ore closest to the starting point.
if not surface then
  local settings = game.surfaces['nauvis'].map_gen_settings
  settings.seed = a.seed
  surface = game.create_surface(a.surface, settings)
end
local radius = 224
surface.request_to_generate_chunks({0, 0}, radius / 32)
surface.force_generate_chunk_requests()
local best, distance
for _, e in pairs(surface.find_entities_filtered{name = 'iron-ore', area = {{-radius, -radius}, {radius, radius}}}) do
  local d = e.position.x ^ 2 + e.position.y ^ 2
  if not distance or d < distance then best, distance = e.position, d end
end
if not best then return fail('no iron ore nearby') end
-- The edge of the area must exist too when the ore is far away.
surface.request_to_generate_chunks(best, math.ceil(a.size / 64) + 1)
surface.force_generate_chunk_requests()
return {ok = true, x = math.floor(best.x), y = math.floor(best.y)}
