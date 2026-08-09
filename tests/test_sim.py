"""Invarianten van de simulator.

Dit is de fundering: een stille regressie hier vergiftigt elk
trainingsresultaat, en je merkt het pas als een run "gewoon niet leert".
Elke test legt één gedrag vast, met een minimale layout.
"""

import numpy as np
import pytest

from factosim.sim import (
    Config, FactoSim,
    EMPTY, DRILL, BELT, INSERTER, FURNACE, CHEST,
    NO_ITEM, ORE, PLATE,
    DX, DY, GROOTTE_H, GROOTTE_W,
)


def make_sim(n_envs=1, h=6, w=6, ore_patch=(0, 0, 1, 1), **kw):
    return FactoSim(Config(n_envs=n_envs, height=h, width=w,
                           ore_patch=ore_patch, **kw))


def place1(sim, y, x, ent, d=1, env=0):
    return sim.place([env], [y], [x], [ent], [d])


# --------------------------------------------------------------- belts

def test_belt_transporteert_een_tegel_per_periode():
    sim = make_sim()
    place1(sim, 2, 1, BELT, 1)
    place1(sim, 2, 2, BELT, 1)
    sim.item[0, 2, 1] = ORE

    sim.step(1)                       # tick 0 -> belt-stap
    assert sim.item[0, 2, 1] == NO_ITEM
    assert sim.item[0, 2, 2] == ORE


def test_belt_beweegt_niet_tussen_periodes():
    sim = make_sim()
    for x in (1, 2, 3):
        place1(sim, 2, x, BELT, 1)
    sim.item[0, 2, 1] = ORE

    sim.step(1)                       # eerste stap gebeurt op tick 0
    assert sim.item[0, 2, 2] == ORE
    sim.step(sim.cfg.belt_period - 1)  # nog geen nieuwe belt-stap
    assert sim.item[0, 2, 2] == ORE
    sim.step(1)                        # nu wel
    assert sim.item[0, 2, 3] == ORE


def test_belt_blokkeert_op_bezet_doel():
    """Twee items achter elkaar op een belt die naar een niet-belt kijkt:
    het voorste kan nergens heen, dus het achterste ook niet."""
    sim = make_sim()
    place1(sim, 2, 1, BELT, 1)
    place1(sim, 2, 2, BELT, 1)        # (2,3) is leeg -> geen belt, dus doodlopend
    sim.item[0, 2, 1] = ORE
    sim.item[0, 2, 2] = PLATE

    sim.step(1)
    assert sim.item[0, 2, 1] == ORE   # geblokkeerd
    assert sim.item[0, 2, 2] == PLATE


def test_belt_naar_rand_beweegt_niet():
    sim = make_sim()
    place1(sim, 2, 5, BELT, 1)        # kijkt naar buiten het grid (w=6)
    sim.item[0, 2, 5] = ORE
    sim.step(1)
    assert sim.item[0, 2, 5] == ORE


def test_samenvloeien_de_doorlopende_belt_gaat_voor():
    """Twee belts duwen naar dezelfde cel. Er mag er maar één winnen, en het
    moet de DOORLOPENDE zijn -- die met dezelfde richting als de doeltegel.
    De invoeger vult alleen de gaten, zoals in het spel (SPELREGELS.md N11).

    Let op: per doeltegel kan er hooguit één doorlopende bron zijn, dus deze
    regel is nooit dubbelzinnig."""
    sim = make_sim()
    place1(sim, 2, 1, BELT, 1)        # oost -> (2,2), DOORLOPEND
    place1(sim, 1, 2, BELT, 2)        # zuid -> (2,2), voegt in
    place1(sim, 2, 2, BELT, 1)        # doel, kijkt oost naar leegte
    sim.item[0, 2, 1] = ORE
    sim.item[0, 1, 2] = PLATE

    sim.step(1)
    verplaatst = int(sim.item[0, 2, 1] == NO_ITEM) + int(sim.item[0, 1, 2] == NO_ITEM)
    assert verplaatst == 1, "precies één bron mag winnen"
    assert sim.item[0, 2, 2] == ORE, "de doorlopende belt hoort voor te gaan"
    assert sim.item[0, 1, 2] == PLATE, "de invoeger blijft wachten"


def test_samenvloeien_zonder_doorlopende_belt_wint_de_laagste_index():
    """Zijn beide bronnen invoegers, dan beslist de index -- deterministisch,
    geen dobbelsteen. Reproduceerbaar boven realistisch."""
    sim = make_sim()
    place1(sim, 1, 2, BELT, 2)        # zuid -> (2,2), index 1*6+2 = 8
    place1(sim, 3, 2, BELT, 0)        # noord -> (2,2), index 3*6+2 = 20
    place1(sim, 2, 2, BELT, 1)        # doel kijkt oost: geen enkele bron is doorlopend
    sim.item[0, 1, 2] = ORE
    sim.item[0, 3, 2] = PLATE

    sim.step(1)
    verplaatst = int(sim.item[0, 1, 2] == NO_ITEM) + int(sim.item[0, 3, 2] == NO_ITEM)
    assert verplaatst == 1, "precies één bron mag winnen"
    assert sim.item[0, 2, 2] == ORE, "laagste bron-index wint"


def test_inserter_pakt_niet_uit_een_drill():
    """In Factorio duwt een drill alleen op zijn eigen outputtegel; een
    inserter kan er niets uit halen (SPELREGELS.md N9). Stond hier wel, en gaf
    een keten van 3 tegels die in het spel niet bestaat."""
    sim = make_sim(ore_patch=(2, 1, 1, 1))
    place1(sim, 2, 1, DRILL, 0)       # noord: duwt naar (1,1), daar ligt niets
    place1(sim, 2, 2, INSERTER, 1)    # pakt van (2,1) = de drill, zet op (2,3)
    place1(sim, 2, 3, CHEST, 1)

    sim.step(600)
    assert sim.buf_out[0, 2, 1] > 0, "de drill hoort wel te produceren"
    assert sim.chest[0, ORE] == 0, "maar de inserter mag er niets uit halen"


def test_inserter_pakt_wel_uit_een_furnace():
    """De tegenhanger van de vorige test: uit machines mag het wel, anders
    valt de plaatketen stil."""
    sim = make_sim(h=8, w=8)
    place1(sim, 2, 1, FURNACE, 1)       # 2x2: rijen 2-3, kolommen 1-2
    place1(sim, 2, 3, INSERTER, 1)      # pakt van (2,2) = de furnace
    place1(sim, 2, 4, CHEST, 1)
    sim.buf_out[0, 2, 1] = 3            # buffer staat op het anker

    sim.step(600)
    assert sim.chest[0, PLATE] > 0


@pytest.mark.parametrize("ins,d", [((1, 2), 0), ((4, 2), 2),
                                   ((2, 4), 1), ((3, 1), 3)])
def test_inserter_bedient_een_2x2_furnace_vanaf_elke_zijde(ins, d):
    """de buffers staan op het anker, maar de inserter staat tegen
    een willekeurige footprint-tegel aan. Zonder de doorverwijzing via
    `anker` werkt alleen de zijde waar het anker toevallig ligt.

    Let op de richtingen: een inserter pakt van ACHTER zich, dus hij kijkt
    van de furnace wég. De vier gevallen raken elk een andere footprint-tegel,
    en maar één daarvan is het anker."""
    sim = make_sim(h=8, w=8)
    place1(sim, 2, 2, FURNACE, 1)       # rijen 2-3, kolommen 2-3; anker (2,2)
    sim.buf_out[0, 2, 2] = 5

    y, x = ins
    place1(sim, y, x, INSERTER, d)
    bron = (y - DY[d], x - DX[d])
    assert sim.ent[0, bron[0], bron[1]] == FURNACE, "test zelf klopt niet"
    kist = (y + DY[d], x + DX[d])
    place1(sim, int(kist[0]), int(kist[1]), CHEST, 1)

    sim.step(600)
    assert sim.chest[0, PLATE] > 0, f"inserter op {ins} richting {d} deed niets"


def test_belt_keten_schuift_hele_rij_op():
    """Fixed-point: een volle rij belts schuift in één stap volledig op
    zodra de kop vrijkomt."""
    sim = make_sim(w=8)
    for x in range(1, 6):
        place1(sim, 2, x, BELT, 1)
    place1(sim, 2, 6, BELT, 1)
    for x in range(1, 6):
        sim.item[0, 2, x] = ORE       # (2,6) leeg -> kop kan opschuiven

    sim.step(1)
    assert sim.item[0, 2, 1] == NO_ITEM
    assert (sim.item[0, 2, 2:7] == ORE).all()


# ----------------------------------------------------------- plaatsing

def test_drill_alleen_op_erts():
    """De drill is 3x3 en verankert linksboven; minstens één HOEK moet op
    erts liggen."""
    sim = make_sim(h=9, w=9, ore_patch=(2, 1, 1, 1))
    assert place1(sim, 2, 1, DRILL)[0], "hoek op erts moet mogen"
    assert not place1(sim, 5, 5, DRILL)[0], "geen enkele hoek op erts mag niet"
    assert sim.ent[0, 5, 5] == EMPTY


def test_drill_mag_met_elke_hoek_op_erts_staan():
    """Vier plaatsingen die het ertsblokje elk met een andere hoek raken."""
    for anker in [(2, 2), (2, 0), (0, 2), (0, 0)]:
        sim = make_sim(h=9, w=9, ore_patch=(2, 2, 1, 1))
        assert place1(sim, *anker, DRILL)[0], f"anker {anker} hoort te mogen"


def test_drill_past_niet_meer_bij_de_rand():
    """Een 3x3 kan niet verankeren op de laatste twee rijen of kolommen.
    Dat maakt een deel van de actieruimte permanent illegaal."""
    sim = make_sim(h=6, w=6, ore_patch=(4, 4, 2, 2))
    assert not place1(sim, 4, 4, DRILL)[0], "footprint valt van het bord"
    assert sim.ent[0, 4, 4] == EMPTY


def test_drill_bezet_negen_cellen_maar_produceert_een_keer():
    """negen cellen, één anker, één productielijn."""
    sim = make_sim(h=9, w=9, ore_patch=(2, 1, 1, 1))
    place1(sim, 2, 1, DRILL, 1)
    blok = sim.ent[0, 2:5, 1:4]
    assert (blok == DRILL).all(), "de hele 3x3 hoort bezet te zijn"
    assert (sim.ent[0] == DRILL).sum() == 9

    ankers = sim.is_anker()[0] & (sim.ent[0] == DRILL)
    assert ankers.sum() == 1, "precies één ankercel"
    assert ankers[2, 1], "en dat is de linkerbovenhoek"

    sim.step(sim.cfg.drill_ticks * 3 + 5)
    assert sim.buf_out[0, 2, 1] == 3, "drie erts na drie cycli, niet 27"
    assert sim.buf_out[0, 2:5, 1:4].sum() == 3, "buffer staat alleen op het anker"


def test_overlappende_plaatsing_wordt_geweigerd():
    """ook als alleen een hoek overlapt."""
    sim = make_sim(h=9, w=9, ore_patch=(2, 1, 2, 2))
    assert place1(sim, 2, 1, DRILL, 1)[0]          # rijen 2-4, kolommen 1-3
    assert not place1(sim, 4, 3, DRILL, 1)[0], "hoekoverlap op (4,3)"
    assert not place1(sim, 3, 2, BELT, 1)[0], "midden in de drill"
    assert place1(sim, 2, 4, BELT, 1)[0], "er net naast mag wel"


def test_niet_op_bezette_cel():
    sim = make_sim()
    assert place1(sim, 2, 2, BELT)[0]
    assert not place1(sim, 2, 2, CHEST)[0]
    assert sim.ent[0, 2, 2] == BELT


def test_place_werkt_alleen_op_opgegeven_envs():
    sim = make_sim(n_envs=4)
    sim.place([1], [2], [2], [BELT], [1])
    assert sim.ent[1, 2, 2] == BELT
    assert (sim.ent[[0, 2, 3], 2, 2] == EMPTY).all()


def test_place_ververst_targets():
    """front/back zijn afgeleid van dirn; vergeet je de refresh dan duwt
    een nieuwe entiteit stil naar de verkeerde cel."""
    sim = make_sim()
    place1(sim, 2, 2, BELT, d=2)      # zuid
    verwacht = (3 * sim.W + 2)
    assert sim.front[0, 2 * sim.W + 2] == verwacht


# ------------------------------------------------------------ machines

def test_drill_produceert_erts():
    sim = make_sim(ore_patch=(2, 1, 1, 1))
    place1(sim, 2, 1, DRILL, 1)
    sim.step(sim.cfg.drill_ticks + 1)
    assert sim.buf_out[0, 2, 1] >= 1


def test_machine_stopt_bij_volle_outputbuffer():
    sim = make_sim(ore_patch=(2, 1, 1, 1))
    place1(sim, 2, 1, DRILL, 1)       # kijkt oost naar leegte, kan niets lozen
    sim.step(sim.cfg.drill_ticks * (sim.cfg.machine_out_cap + 5))
    assert sim.buf_out[0, 2, 1] == sim.cfg.machine_out_cap


def test_drill_duwt_op_het_midden_van_een_zijde():
    """de uitvoertegel is het midden van één zijde van de 3x3, niet
    de cel voor het anker. Anker (2,1) naar het oosten geeft (3,4)."""
    sim = make_sim(h=9, w=9, ore_patch=(2, 1, 1, 1))
    place1(sim, 2, 1, DRILL, 1)
    place1(sim, 3, 4, BELT, 1)          # de uitvoertegel
    place1(sim, 2, 4, BELT, 1)          # ernaast: mag niets krijgen
    place1(sim, 4, 4, BELT, 1)          # ernaast: mag niets krijgen

    sim.step(sim.cfg.drill_ticks + 2)
    assert sim.item[0, 3, 4] == ORE, "hier hoort het erts te landen"
    assert sim.item[0, 2, 4] == NO_ITEM
    assert sim.item[0, 4, 4] == NO_ITEM


@pytest.mark.parametrize("d,uit", [(0, (1, 2)), (1, (3, 4)),
                                   (2, (5, 2)), (3, (3, 0))])
def test_uitvoertegel_klopt_voor_elke_richting(d, uit):
    """S38, alle vier de zijden. Anker (2,1), footprint rijen 2-4 kolommen 1-3."""
    sim = make_sim(h=9, w=9, ore_patch=(2, 1, 1, 1))
    place1(sim, 2, 1, DRILL, d)
    place1(sim, uit[0], uit[1], BELT, 1)
    sim.step(sim.cfg.drill_ticks + 2)
    assert sim.item[0, uit[0], uit[1]] == ORE


def test_drill_met_output_buiten_het_bord_levert_niets():
    """S40. Anker (2,1) naar het westen mikt op kolom 0; leg hem zo neer dat
    die tegel buiten valt."""
    sim = make_sim(h=9, w=9, ore_patch=(2, 0, 1, 1))
    place1(sim, 2, 0, DRILL, 3)         # west -> (3,-1), bestaat niet
    sim.step(sim.cfg.drill_ticks * 2 + 5)
    assert sim.buf_out[0, 2, 0] > 0, "hij produceert wel"
    assert (sim.item[0] == ORE).sum() == 0, "maar levert nergens af"


def test_furnace_smelt_erts_naar_plaat():
    sim = make_sim()
    place1(sim, 2, 2, FURNACE, 1)
    sim.buf_in[0, 2, 2] = 4
    sim.fuel[0, 2, 2] = sim.cfg.coal_ticks      # burner: zonder dit geen vuur
    sim.step(sim.cfg.furnace_ticks + 2)
    assert sim.buf_out[0, 2, 2] >= 1
    assert sim.buf_in[0, 2, 2] < 4


def test_furnace_zonder_brandstof_smelt_niet():
    """Een stone furnace is een burner (DEC-23). Zonder coal blijft het erts
    staan, hoeveel er ook in zit -- en dat moet zichtbaar zijn, want anders
    lijkt een task onoplosbaar terwijl alleen de brandstof ontbreekt."""
    sim = make_sim()
    place1(sim, 2, 2, FURNACE, 1)
    sim.buf_in[0, 2, 2] = 4
    sim.step(sim.cfg.furnace_ticks * 4)
    assert sim.buf_out[0, 2, 2] == 0, "hij smelt zonder brandstof"
    assert sim.buf_in[0, 2, 2] == 4, "en verbruikt ook geen erts"


def test_een_coal_is_goed_voor_dertien_platen():
    """4 MJ / 90 kW = 44,4 s = 667 ticks, en een plaat kost 48 ticks. Dat is
    de verhouding uit het spel; hij mag niet stilletjes verschuiven.

    De outputbuffer wordt elke tick geleegd, anders meet deze test
    `machine_out_cap` (8) in plaats van de brandstof -- dat gebeurde bij het
    schrijven ervan.
    """
    sim = make_sim(machine_out_cap=1000, machine_in_cap=1000)
    place1(sim, 2, 2, FURNACE, 1)
    sim.buf_in[0, 2, 2] = 100
    sim.fuel[0, 2, 2] = sim.cfg.coal_ticks
    sim.step(sim.cfg.coal_ticks + sim.cfg.furnace_ticks * 2)
    verwacht = sim.cfg.coal_ticks // sim.cfg.furnace_ticks     # 13
    assert sim.buf_out[0, 2, 2] == verwacht, (
        f"{sim.buf_out[0, 2, 2]} platen uit een coal, verwacht {verwacht}")
    assert sim.fuel[0, 2, 2] < sim.cfg.furnace_ticks, "brandstof niet op"


def test_furnace_zonder_input_produceert_niets():
    sim = make_sim()
    place1(sim, 2, 2, FURNACE, 1)
    sim.step(sim.cfg.furnace_ticks * 3)
    assert sim.buf_out[0, 2, 2] == 0


# ----------------------------------------------------------- inserters

def test_inserter_belt_naar_chest():
    sim = make_sim()
    place1(sim, 2, 1, BELT, 1)
    place1(sim, 2, 2, INSERTER, 1)    # back=(2,1), front=(2,3)
    place1(sim, 2, 3, CHEST, 1)
    sim.item[0, 2, 1] = ORE

    sim.step(2)
    assert sim.chest[0, ORE] == 1
    assert sim.item[0, 2, 1] == NO_ITEM


def test_inserter_weigert_verkeerd_recept_item():
    """Furnace accepteert ORE. Een PLATE mag er niet in."""
    sim = make_sim()
    place1(sim, 2, 1, BELT, 1)
    place1(sim, 2, 2, INSERTER, 1)
    place1(sim, 2, 3, FURNACE, 1)
    sim.item[0, 2, 1] = PLATE

    sim.step(4)
    assert sim.buf_in[0, 2, 3] == 0
    assert sim.item[0, 2, 1] == PLATE, "item blijft liggen"


def test_inserter_respecteert_swing_tijd():
    sim = make_sim()
    place1(sim, 2, 1, BELT, 1)
    place1(sim, 2, 2, INSERTER, 1)
    place1(sim, 2, 3, CHEST, 1)
    sim.item[0, 2, 1] = ORE
    sim.step(1)
    assert sim.chest[0, ORE] == 1

    sim.item[0, 2, 1] = ORE           # meteen nieuw item aanbieden
    sim.step(sim.cfg.inserter_ticks - 2)
    assert sim.chest[0, ORE] == 1, "inserter moet nog swingen"
    sim.step(3)
    assert sim.chest[0, ORE] == 2


def test_inserter_aan_de_rand_doet_niets():
    sim = make_sim()
    place1(sim, 2, 0, INSERTER, 3)    # back buiten grid
    sim.step(5)                        # mag niet crashen
    assert sim.chest[0].sum() == 0


# ------------------------------------------------------- vectorisatie

def test_alle_envs_blijven_identiek_bij_identieke_bouw():
    """De kern van de opzet: N werelden zijn een dimensie. Bouw je ze
    identiek, dan moeten ze tick voor tick identiek blijven."""
    n = 8
    sim = make_sim(n_envs=n, h=8, w=10, ore_patch=(4, 1, 1, 1))
    idx = np.arange(n)

    def place_all(y, x, ent, d=1):
        sim.place(idx, np.full(n, y), np.full(n, x),
                  np.full(n, ent), np.full(n, d))

    # drill 3x3 op anker (4,1) -> rijen 4-6, kolommen 1-3; uitvoer op (5,4)
    place_all(4, 1, DRILL)
    for x in range(4, 6):
        place_all(5, x, BELT)
    place_all(5, 6, INSERTER)
    place_all(5, 7, CHEST)

    sim.step(400)
    for naam, arr in (("item", sim.item), ("buf_out", sim.buf_out),
                      ("buf_in", sim.buf_in), ("timer", sim.timer)):
        assert (arr == arr[0]).all(), f"{naam} loopt uiteen tussen envs"
    assert (sim.chest == sim.chest[0]).all()
    assert sim.chest[0, ORE] > 0


def test_envs_zijn_onafhankelijk():
    sim = make_sim(n_envs=3)
    place1(sim, 2, 1, BELT, 1, env=1)
    place1(sim, 2, 2, BELT, 1, env=1)
    sim.item[1, 2, 1] = ORE

    sim.step(1)
    assert sim.item[1, 2, 2] == ORE
    assert sim.item[0].sum() == 0 and sim.item[2].sum() == 0


def test_reset_wist_alles():
    sim = make_sim(ore_patch=(2, 1, 1, 1))
    place1(sim, 2, 1, DRILL, 1)
    sim.step(100)
    sim.reset()
    assert sim.tick == 0
    assert (sim.ent == EMPTY).all()
    assert sim.chest.sum() == 0
    assert sim.ore[0, 2, 1], "erts hoort na reset terug te zijn"


# ------------------------------------------------- betekenisloze richting

def test_richting_van_furnace_en_chest_doet_niets():
    """Vastgelegd gedrag, geen wens: de sim leest `front`/`back` alleen bij
    belts, drills en inserters. Vier identieke ketens die alleen in de
    richting van hun furnace en chest verschillen, horen exact hetzelfde
    te doen.

    Dit is de reden dat 1296 van de 3456 bouwacties duplicaten zijn
    (docs/SPELREGELS.md §7A). Gaat deze test ooit vallen, dan is die
    conclusie achterhaald en moet het document mee.
    """
    sim = FactoSim(Config(n_envs=4, height=12, width=12,
                          ore_patch=(7, 1, 2, 2)))
    alle = np.arange(4)

    def plaats(y, x, ent, d):
        sim.place(alle, np.full(4, y), np.full(4, x),
                  np.full(4, ent), np.full(4, d))

    plaats(7, 1, DRILL, 1)
    for x in range(2, 7):
        plaats(7, x, BELT, 1)
    plaats(7, 7, INSERTER, 1)
    # alleen hier verschillen de werelden: elke wereld een andere richting
    sim.place(alle, np.full(4, 7), np.full(4, 8), np.full(4, FURNACE), alle)
    plaats(7, 9, INSERTER, 1)
    sim.place(alle, np.full(4, 7), np.full(4, 10), np.full(4, CHEST), alle)

    sim.step(2000)

    assert len(set(sim.chest[:, PLATE].tolist())) == 1
    for veld in ("ent", "item", "buf_in", "buf_out", "timer"):
        arr = getattr(sim, veld)
        for i in range(1, 4):
            assert np.array_equal(arr[0], arr[i]), (
                f"{veld} verschilt bij furnace-richting {i}")


# -------------------------------------------------------- regressie

@pytest.mark.slow
def test_demo_keten_levert_24_platen():
    """Referentiewaarde uit docs/FINDINGS.md F1. Verandert dit getal, dan
    is het gedrag van de simulator veranderd -- dat mag, maar dan moet
    FINDINGS.md mee en moet je weten waarom.

    Geschiedenis: 35 tot 2026-08-06, toen 23 door het ijken van de timings
    (SPELREGELS.md N5/N6), nu 24 doordat entiteiten echte groottes kregen
    (ARCHITECTURE §2). De keten is korter geworden -- drie belts in plaats van
    vijf, want de 3x3-drill en de 2x2-furnace nemen zelf ruimte in.

    De layout komt uit `tasks.plaatketen()` en staat hier niet nog een keer:
    een tweede kopie is precies wat er bij de vorige wijziging achterbleef."""
    from factosim.tasks import ORE_PATCH, plaatketen, zet_coal_bron

    sim = FactoSim(Config(n_envs=2, height=12, width=12, ore_patch=ORE_PATCH))
    for (y, x, ent, d) in plaatketen():
        assert place1(sim, y, x, ent, d)[0], f"{ent} op ({y},{x}) mislukte"
    zet_coal_bron(sim)

    sim.step(1200)
    assert sim.chest[0, PLATE] == 24


def test_met_alle_groottes_op_1x1_gedraagt_de_sim_zich_als_vroeger(monkeypatch):
    """**De belangrijkste test van de multitile-wijziging**.

    Zet je alle footprints terug op 1x1, dan moet de simulator exact doen wat
    hij vóór 2026-08-07 deed: dezelfde keten, dezelfde 23 platen (F1 van toen).

    Waarom dit ertoe doet: zonder deze test is elke afwijking dubbelzinnig.
    Levert een task ineens andere cijfers, dan is de vraag "is de wereld
    veranderd of is het ankerwerk stuk?". Deze test beantwoordt die vraag.
    """
    monkeypatch.setattr("factosim.sim.GROOTTE_H", np.ones(7, np.int32))
    monkeypatch.setattr("factosim.sim.GROOTTE_W", np.ones(7, np.int32))

    sim = FactoSim(Config(n_envs=2, height=10, width=12, ore_patch=(4, 1, 2, 2)))
    place1(sim, 4, 2, DRILL, 1)
    for x in range(3, 8):
        place1(sim, 4, x, BELT, 1)
    place1(sim, 4, 8, INSERTER, 1)
    place1(sim, 4, 9, FURNACE, 1)
    place1(sim, 4, 10, INSERTER, 1)
    place1(sim, 4, 11, CHEST, 1)
    # Ruim brandstof: deze test gaat over de GROOTTES, niet over de burner.
    sim.fuel[0, 4, 9] = sim.cfg.coal_ticks * 10

    sim.step(1200)
    assert sim.chest[0, PLATE] == 23, "de 1x1-terugval reproduceert F1 niet meer"


def test_uitvoertegel_valt_bij_1x1_samen_met_de_cel_ervoor(monkeypatch):
    """de zijde-middenformule moet bij 1x1 hetzelfde geven als `front`.
    Doet hij dat niet, dan is de formule zelf verkeerd afgeleid."""
    monkeypatch.setattr("factosim.sim.GROOTTE_H", np.ones(7, np.int32))
    monkeypatch.setattr("factosim.sim.GROOTTE_W", np.ones(7, np.int32))

    sim = make_sim(h=7, w=7, ore_patch=(3, 3, 1, 1))
    for d in range(4):
        sim.dirn[:] = d
        sim._refresh_targets()
        assert np.array_equal(sim.uit, sim.front), f"richting {d} wijkt af"
        assert np.array_equal(sim.uit_ok, sim.front_ok)


def test_plaatketen_past_precies_op_twaalf_kolommen():
    """12x12 blijft, en dat is krap voor de plaatketen. Loopt hij ooit
    van het bord, dan hoort dat hier te knallen en niet in een training."""
    from factosim.tasks import plaatketen
    kolommen = [x + int(GROOTTE_W[ent]) - 1 for (_, x, ent, _) in plaatketen()]
    assert max(kolommen) == 11, f"laatste kolom is {max(kolommen)}, niet 11"
