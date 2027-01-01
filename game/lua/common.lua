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
-- Everything that covers a part of this tile. A bit smaller than the tile, or
-- the game also counts what only touches its edge.
local function on_tile(x, y, kinds)
  return surface.find_entities_filtered{area = {{x + 0.01, y + 0.01}, {x + 0.99, y + 0.99}}, type = kinds}
end
local function fail(reason) return {ok = false, reason = reason} end
local function inside(area, x, y, w, h)
  return x >= area.x and y >= area.y and x + w <= area.x + area.w and y + h <= area.y + area.h
end
-- Machines that turn ingredients into a product.
local CRAFTS = {['assembling-machine'] = true, furnace = true, ['rocket-silo'] = true}
local function output_inventory(e)
  return CRAFTS[e.type] and e.get_output_inventory() or nil
end
local function box(area, margin)
  margin = margin or 0
  return {{area.x - margin, area.y - margin}, {area.x + area.w + margin, area.y + area.h + margin}}
end
-- Machines at the edge drop and mine a few tiles outside the area.
local MARGIN = 5
local function remove_ground_items(area)
  for _, e in pairs(surface.find_entities_filtered{area = box(area, MARGIN), type = 'item-entity'}) do e.destroy() end
end
-- What a player can take away: trees and rocks.
local NATURE = {'tree', 'simple-entity'}
-- A real map, without cliffs: only explosives take those away, which come much
-- later. Ore and water lie where they would lie with cliffs.
local function create_map(seed)
  local settings = game.surfaces['nauvis'].map_gen_settings
  settings.seed = seed
  settings.cliff_settings = {name = 'cliff', richness = 0}
  return game.create_surface(a.surface, settings)
end
-- A building that is not ours: in the way, and it stays.
-- Rocks are buildings too for the game, but there is no item for them.
local function is_not_ours(e)
  return e.prototype.is_building and e.prototype.items_to_place_this and e.force ~= force
end
local function is_water(x, y) return surface.get_tile(x, y).collides_with('player-layer') end
-- New ore removes random trees and cliffs around it, unless told not to.
local function put_ore(name, position, amount)
  return surface.create_entity{name = name, position = position, amount = amount,
                               enable_tree_removal = false, enable_cliff_removal = false}
end
-- The game removes a tree on which ore lands with a chance of 70 to 80%, and
-- those dice depend on everything the server did before. Remove the few that
-- are left as well, or the same number would not give the same map.
local function remove_trees_on_ore()
  for _, ore in pairs(surface.find_entities_filtered{type = 'resource'}) do
    local b = ore.bounding_box
    local tiles = {{math.floor(b.left_top.x) + 0.01, math.floor(b.left_top.y) + 0.01},
                   {math.ceil(b.right_bottom.x) - 0.01, math.ceil(b.right_bottom.y) - 0.01}}
    for _, tree in pairs(surface.find_entities_filtered{area = tiles, type = 'tree'}) do tree.destroy() end
  end
end
local function generate(s, position, chunks)
  s.request_to_generate_chunks(position, chunks)
  s.force_generate_chunk_requests()
end
-- Real maps only: a surface with a copy of the ore, trees and rocks as they
-- were at the start.
local original_name = a.surface .. '-original'
local original = game.surfaces[original_name]
