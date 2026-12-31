"""What everything is made of and what burns, as the game says it."""

from game.world import World


def test_recipes(w):
    made_from, _ = w.recipes()
    assert made_from["steel-plate"] == ["iron-plate"] and made_from["iron-plate"] == ["iron-ore"]
    assert sorted(made_from["automation-science-pack"]) == ["copper-plate", "iron-gear-wheel"]
    assert "sulfuric-acid" in made_from["processing-unit"]  # a fluid is an ingredient too
    # From the ground or a tree: no recipe.
    assert not {"iron-ore", "copper-ore", "coal", "stone", "wood"} & made_from.keys()


def test_fuels_are_what_a_burner_machine_takes(w):
    _, fuels = w.recipes()
    assert {"coal", "wood", "solid-fuel"} <= set(fuels)
    for i, item in enumerate(("coal", "wood", "iron-plate", "uranium-fuel-cell")):
        x = 2 * i  # one furnace each: it has room for one kind of fuel
        w.place("stone-furnace", x, 4)
        w.insert(x, 4, item, 1)
        assert (item in w.at(x, 4)["fuel"]) == (item in fuels), item


def test_every_world_can_make_steel_and_splitters_and_nothing_else_is_researched(w, lua):
    def researched():
        return set(lua(w, "for name, t in pairs(game.forces.player.technologies) do if t.researched then rcon.print(name) end end").split())
    both = {"steel-processing", "logistics"}
    assert researched() == both
    for recipe in ("steel-plate", "splitter", "underground-belt"):
        assert lua(w, f"rcon.print(tostring(game.forces.player.recipes['{recipe}'].enabled))") == "true", recipe
    # Looking along with as_is changes nothing, a normal connection researches it.
    try:
        for name in both:
            lua(w, f"game.forces.player.technologies['{name}'].researched = false")
        World(w.rcon, as_is=True)
        assert researched() == set()
    finally:
        World(w.rcon)
    assert researched() == both
