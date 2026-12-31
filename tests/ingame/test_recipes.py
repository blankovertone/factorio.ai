"""What everything is made of and what burns, as the game says it."""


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
