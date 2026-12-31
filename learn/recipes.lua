-- What everything is made of and what burns, from the game itself. An item without
-- a recipe of its own name comes out of the ground or from a tree.
local made_from, fuels = {}, {}
for name, recipe in pairs(game.recipe_prototypes) do
  if game.item_prototypes[name] then
    local names = {}
    for _, i in pairs(recipe.ingredients) do names[#names + 1] = i.name end
    if #names > 0 then made_from[name] = names end
  end
end
for name, item in pairs(game.item_prototypes) do
  if item.fuel_category == 'chemical' and item.fuel_value > 0 then fuels[#fuels + 1] = name end
end
table.sort(fuels)
rcon.print(game.table_to_json{made_from = made_from, fuels = fuels})
