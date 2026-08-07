"""Invarianten van de vertaallaag en de trace.

De vertaling is precies zo betrouwbaar als de mate waarin ze de env
volgt. Als `describe()` en `decode()` uit elkaar lopen, kijken we naar een
plaatje dat niet klopt en trekken we conclusies uit een verzinsel -- dat is
erger dan geen plaatje.
"""

import numpy as np
import pytest

from factosim.agents import ScriptedAgent
from factosim.env import (FactoEnv, KLAAR, NOOP, ONGERICHT,
                          EERSTE_PLAATSING)
from factosim.explain import (DIR_NAAM, ENT_NAAM, beschrijf_kist,
                              cell_code, describe_action, grid_rows,
                              render_grid)
from factosim.sim import BELT, CHEST, Config, DRILL, FURNACE, ORE, PLACEABLE
from factosim.tasks import BELT_X, ORE_PATCH, RIJ_VAST, TASKS
from factosim.trace import episode_trace


def make_env(h=8, w=8, **kw):
    return FactoEnv(Config(n_envs=2, height=h, width=w,
                           ore_patch=(1, 1, 2, 2)), **kw)


def test_trace_startpositie_hoort_bij_de_gespeelde_episode():
    """Een taak met variatie trekt bij ELKE reset een nieuwe wereld. Wie de
    startpositie toont door nog eens te resetten, laat een andere wereld zien
    dan die in de trace staat -- gebeurd op 2026-08-06 met B.002, en van
    buitenaf niet te zien omdat beide plaatjes op zichzelf klopten.

    De invariant: de eerste zet van de scripted agent dicht het gat dat in de
    startpositie van de trace staat.
    """
    cfg = Config(n_envs=1, height=12, width=12, ore_patch=ORE_PATCH, seed=0)
    env = TASKS["B.002"](cfg=cfg)
    tr = episode_trace(env, ScriptedAgent(env), n=0)

    start_ent = np.array(tr["stappen"][0]["ent"])
    strook = start_ent[RIJ_VAST, BELT_X.start:BELT_X.stop]
    gat = np.nonzero(strook == 0)[0]
    assert len(gat) == 1, "de startpositie hoort precies één gat te hebben"

    _, y, x, ent, _ = env.decode(np.array([tr["stappen"][1]["actie"]]))
    assert (int(y[0]), int(x[0])) == (RIJ_VAST, int(gat[0]) + BELT_X.start)
    assert int(ent[0]) == BELT


def actie_voor(env, y, x, ent, d):
    return int(env.encode(y, x, ent, d))


# ------------------------------------------------------- actie -> zin

def test_describe_noemt_dezelfde_cel_als_decode():
    """De enige invariant die er echt toe doet: wat de zin zegt, is wat de
    env doet. Een off-by-one hier maakt elke visuele controle waardeloos."""
    env = make_env(h=6, w=7)
    for a in range(EERSTE_PLAATSING, env.n_actions):
        _, y, x, ent, d = env.decode(np.array([a]))
        zin = describe_action(env, a)
        assert f"({int(y[0])},{int(x[0])})" in zin
        assert ENT_NAAM[int(ent[0])] in zin
        if int(ent[0]) not in ONGERICHT:
            assert DIR_NAAM[int(d[0])] in zin


def test_describe_nul_is_niets_doen_en_een_is_klaar():
    env = make_env()
    assert env.describe(NOOP) == "niets doen"
    assert env.describe(KLAAR) == "klaar met bouwen"


def test_describe_ongerichte_types_noemen_geen_richting():
    """Furnace, assembler en chest hebben geen werkzame richting -- niet bij
    ons en niet in het spel (N14). Die toch noemen suggereert betekenis die
    er niet is."""
    env = make_env()
    assert describe_action(env, actie_voor(env, 3, 3, CHEST, 2)) == "chest op (3,3)"
    for ent in ONGERICHT:
        assert "richting" not in describe_action(env, actie_voor(env, 3, 3, ent, 0))


def test_describe_weigert_een_actie_buiten_de_ruimte():
    env = make_env()
    with pytest.raises(ValueError):
        describe_action(env, env.n_actions)


def test_env_describe_is_hetzelfde_als_de_functie():
    env = make_env()
    a = actie_voor(env, 2, 4, BELT, 1)
    assert env.describe(a) == describe_action(env, a)
    assert env.describe(a) == "belt op (2,4) richting oost"


# ------------------------------------------------------------ het bord

def test_celcode_is_altijd_drie_tekens():
    """De schaakbordweergave lijnt alleen uit als elke cel even breed is.

    Met een machine erbij, want die toont zijn uitvoerbuffer als cijfer en is
    daarmee het enige celtype dat van breedte zou kunnen veranderen.
    """
    env = TASKS["B.002"](Config(n_envs=1, height=12, width=12,
                                ore_patch=ORE_PATCH))
    env.reset()
    env.sim.place([0], [4], [4], [FURNACE], [0])
    env.sim.buf_out[0, 4, 4] = 7
    env.step(np.zeros(1, int))
    for rij in grid_rows(env.sim, 0):
        for code in rij:
            assert len(code) == 3, f"celcode {code!r} is niet 3 tekens"


def test_celcode_toont_erts_onder_een_lege_tegel():
    env = make_env()
    env.reset()
    assert cell_code(env.sim, 0, 1, 1) == " : "     # ore_patch = (1,1,2,2)
    assert cell_code(env.sim, 0, 6, 6) == " . "


def test_celcode_toont_entiteit_richting_en_inhoud():
    env = make_env()
    env.reset()
    env.sim.place([0], [4], [4], [BELT], [1])
    assert cell_code(env.sim, 0, 4, 4) == "b>."
    env.sim.item[0, 4, 4] = ORE
    assert cell_code(env.sim, 0, 4, 4) == "b>o"


def test_celcode_toont_de_uitvoerbuffer_van_een_machine():
    env = make_env()
    env.reset()
    env.sim.place([0], [1], [1], [DRILL], [0])     # op erts
    assert cell_code(env.sim, 0, 1, 1) == "D^."
    env.sim.buf_out[0, 1, 1] = 3
    assert cell_code(env.sim, 0, 1, 1) == "D^3"


def test_render_grid_heeft_rij_en_kolomnummers():
    env = make_env(h=5, w=6)
    env.reset()
    tekst = render_grid(env.sim, 0)
    kop = tekst.splitlines()[0]
    assert kop.split() == [str(x) for x in range(6)]
    assert tekst.splitlines()[1].startswith("  0")
    assert "kist: leeg" in tekst


def test_beschrijf_kist_telt_wat_er_geleverd_is():
    env = make_env()
    env.reset()
    assert beschrijf_kist(env.sim, 0) == "leeg"
    env.sim.chest[0, ORE] = 7
    assert beschrijf_kist(env.sim, 0) == "erts=7"


# --------------------------------------------------------------- trace

def test_trace_legt_startpositie_plus_elke_bouwstap_vast():
    env = TASKS["B.001"](Config(n_envs=1, height=12, width=12,
                                 ore_patch=ORE_PATCH))
    tr = episode_trace(env, ScriptedAgent(env), taak="B.001",
                       agent_naam="scripted")
    assert len(tr["stappen"]) == env.build_steps + 1
    assert tr["stappen"][0]["label"] == "startpositie"
    assert [s["stap"] for s in tr["stappen"]] == list(range(len(tr["stappen"])))


def test_trace_toont_dat_de_scripted_agent_t1_oplost():
    """De scripted agent bouwt de keten af (F5.2 gebruikt hem als
    referentie). Levert de trace geen productie op, dan meet de viewer
    iets anders dan de env."""
    env = TASKS["B.001"](Config(n_envs=1, height=12, width=12,
                                 ore_patch=ORE_PATCH))
    tr = episode_trace(env, ScriptedAgent(env), taak="B.001",
                       agent_naam="scripted")
    assert tr["stappen"][-1]["geproduceerd"] > 0
    assert tr["totaal_reward"] > 0


def test_trace_grid_komt_overeen_met_de_sim():
    """De trace mag geen eigen kopie van de wereld zijn."""
    env = TASKS["B.002"](Config(n_envs=1, height=12, width=12,
                                  ore_patch=ORE_PATCH))
    tr = episode_trace(env, ScriptedAgent(env), taak="B.002",
                       agent_naam="scripted")
    laatste = tr["stappen"][-1]
    assert np.array_equal(np.array(laatste["ent"]), env.sim.ent[0])
    assert np.array_equal(np.array(laatste["dir"]), env.sim.dirn[0])


def test_trace_is_json_serialiseerbaar():
    """Hij gaat als JSON de HTML in; een numpy-type breekt dat stil."""
    import json
    env = TASKS["B.001"](Config(n_envs=1, height=12, width=12,
                                 ore_patch=ORE_PATCH))
    tr = episode_trace(env, ScriptedAgent(env), taak="B.001",
                       agent_naam="scripted")
    json.dumps(tr)


def test_viewer_bakt_de_trace_in_de_pagina():
    from factosim.viewer import to_html
    env = TASKS["B.001"](Config(n_envs=1, height=12, width=12,
                                 ore_patch=ORE_PATCH))
    tr = episode_trace(env, ScriptedAgent(env), taak="B.001",
                       agent_naam="scripted")
    html = to_html(tr)
    assert "__TRACE__" not in html and "__TITEL__" not in html
    assert "<!doctype html>" in html
    assert '"taak": "B.001"' in html or '"taak":"B.001"' in html
