"""I.003 -- I.001 zonder de richtingskanalen.

Een ablatie is alleen iets waard als er precies één ding verschilt. Deze
tests leggen dat vast: dezelfde wereld, dezelfde netwerkvorm, alleen de twee
pijlkanalen leeg. Verschuift er iets anders mee, dan meet de vergelijking
niet meer wat hij beweert te meten.
"""
import numpy as np

from factosim.sim import Config
from factosim.tasks import ORE_PATCH, TASKS


def _env(naam, n=256, **kw):
    env = TASKS[naam](Config(n_envs=n, height=12, width=12,
                             ore_patch=ORE_PATCH, seed=0), **kw)
    env.reset()
    return env


def test_de_vlag_wint_niet_van_de_task():
    """`build_env()` geeft `doelrichting` altijd expliciet mee.

    Een `setdefault` in `i003()` zou daardoor stil overschreven worden en de
    ablatie zou identiek aan I.001 draaien zonder dat iets dat meldt. Deze
    test is er om die stille gelijkheid te betrappen.
    """
    assert _env("I.003", n=8, doelrichting=True).doelrichting is False


def test_zelfde_netwerkvorm_als_i001():
    """Zelfde aantal kanalen en acties, dus een checkpoint past zonder
    migratie -- dat is wat de vergelijking zuiver maakt."""
    a, b = _env("I.001", n=8), _env("I.003", n=8)
    assert a.n_channels == b.n_channels
    assert a.n_actions == b.n_actions
    assert a.build_steps == b.build_steps
    assert a.palette == b.palette
    assert a.target == b.target


def test_alleen_de_twee_pijlkanalen_verschillen():
    """Kanaal voor kanaal, op dezelfde seed: alles gelijk behalve dy en dx."""
    a, b = _env("I.001"), _env("I.003")
    oa, ob = a.observe(), b.observe()
    for k in range(a.n_channels):
        gelijk = np.allclose(oa[:, k], ob[:, k])
        if k in (a.k_doel_dy, a.k_doel_dx):
            assert not gelijk, f"kanaal {k} zou moeten verschillen"
        else:
            assert gelijk, f"kanaal {k} verschilt en zou dat niet moeten"


def test_de_pijlkanalen_zijn_nul_en_niet_weg():
    """Nul, geen ontbrekend kanaal. Zou het kanaal wegvallen, dan verandert de
    vorm van de eerste conv-laag en past een I.001-checkpoint niet meer."""
    e = _env("I.003")
    o = e.observe()
    assert o[:, e.k_doel_dy].max() == 0.0 and o[:, e.k_doel_dx].max() == 0.0
    # en bij I.001 staat er wél iets in, anders test het bovenstaande niets
    oa = _env("I.001").observe()
    assert np.abs(oa[:, e.k_doel_dy]).max() > 0.0


def test_i003_staat_niet_in_het_curriculum():
    """Het is een ablatie, geen trede. Wie de ladder afloopt moet hem niet
    tegenkomen."""
    from factosim.tasks import CURRICULUM_I
    assert "I.003" not in CURRICULUM_I
