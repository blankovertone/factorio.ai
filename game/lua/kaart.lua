-- Maakt een echte kaart met deze seed (als ze er nog niet is) en zoekt het
-- ijzererts dat het dichtst bij het startpunt ligt.
if not f then
  local s = game.surfaces['nauvis'].map_gen_settings
  s.seed = a.seed
  f = game.create_surface(a.vlak, s)
end
local straal = 224
f.request_to_generate_chunks({0, 0}, straal / 32)
f.force_generate_chunk_requests()
local beste, afstand
for _, e in pairs(f.find_entities_filtered{name = 'iron-ore', area = {{-straal, -straal}, {straal, straal}}}) do
  local d = e.position.x ^ 2 + e.position.y ^ 2
  if not afstand or d < afstand then beste, afstand = e.position, d end
end
if not beste then return fout('geen ijzererts in de buurt') end
-- Ook de rand van het veld moet bestaan als het erts ver weg ligt.
f.request_to_generate_chunks(beste, math.ceil(a.grootte / 64) + 1)
f.force_generate_chunk_requests()
return {ok = true, x = math.floor(beste.x), y = math.floor(beste.y)}
