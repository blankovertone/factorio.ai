-- Makes the area as it was before anything was built. Cliffs and water are left
-- alone: nothing we do removes them.
for _, e in pairs(surface.find_entities_filtered{area = box(a.area), force = force}) do
  if e.valid and e.type ~= 'character' then e.destroy() end
end
remove_ground_items(a.area)
surface.clear_pollution()
if original then
  -- Replace all ore instead of correcting amounts: then the order in which
  -- drills find it is the same every time too.
  local ore = {area = box(a.area, MARGIN), type = 'resource'}
  for _, e in pairs(surface.find_entities_filtered(ore)) do e.destroy() end
  for _, e in pairs(original.find_entities_filtered(ore)) do
    put_ore(e.name, e.position, e.amount).graphics_variation = e.graphics_variation
  end
  -- Trees and rocks too, all of them: pollution also changes how a tree looks.
  local nature = {area = box(a.area, MARGIN), type = NATURE}
  for _, e in pairs(surface.find_entities_filtered(nature)) do e.destroy() end
  local copies = original.find_entities_filtered(nature)
  if #copies > 0 then
    original.clone_entities{entities = copies, destination_offset = {0, 0}, destination_surface = surface}
  end
end
return {ok = true}
