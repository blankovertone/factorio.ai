-- What it takes to make one of each item, counted in what comes out of the
-- ground or from a tree: the game's own recipes, followed all the way down.
local known = {}
local function raw(name)
  if known[name] then return known[name] end
  local recipe = game.recipe_prototypes[name]
  if not recipe then return 1 end
  known[name] = 1  -- a recipe that needs its own product would never end
  local total, made = 0, 1
  for _, i in pairs(recipe.ingredients) do total = total + i.amount * raw(i.name) end
  for _, p in pairs(recipe.products) do if p.name == name then made = p.amount end end
  known[name] = total / made
  return known[name]
end
local amounts = {}
for _, name in pairs(a.names) do
  if not game.item_prototypes[name] then return fail('unknown: ' .. name) end
  amounts[name] = raw(name)
end
return {ok = true, amounts = amounts}
