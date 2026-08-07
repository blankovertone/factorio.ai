"""Invarianten van de warm start.

Warm start is geen versnelling maar een voorwaarde: op vier van de dertien
tredes is de random vloer exact nul (F13), en daar leert een netwerk dat
from scratch begint per definitie niets.

De fout die dit moet uitsluiten is stil: een `load_state_dict` die niets
laadt, of laadt op de verkeerde vorm, geeft geen foutmelding maar wel een
policy die opnieuw moet beginnen. Dan lijkt het alsof transfer niet werkt
terwijl er nooit iets overgedragen is.

Torch staat niet op de laptop (ARM64, `.venv-werk`), dus dit bestand slaat
zichzelf daar over.
"""

import numpy as np
import pytest

torch = pytest.importorskip("torch", reason="torch staat niet in deze venv")

from factosim.sim import Config
from factosim.tasks import ORE_PATCH, TASKS
from factosim.train.ppo import ActorCritic, laad_warm_start


def make_env(taak="B.001", n_envs=4):
    return TASKS[taak](Config(n_envs=n_envs, height=12, width=12,
                              ore_patch=ORE_PATCH, seed=0))


def make_net(env, seed=0):
    torch.manual_seed(seed)
    return ActorCritic(env.n_channels, env.n_actions,
                       env.cfg.height, env.cfg.width)


def greedy(net, obs):
    with torch.no_grad():
        logits, _ = net(torch.as_tensor(obs))
    return logits.argmax(-1).numpy()


# ------------------------------------------------------------- laden

def test_geladen_policy_kiest_dezelfde_acties():
    """De kerncontrole: na een warm start doet het netwerk exact wat het
    opgeslagen netwerk deed. Zo niet, dan is er niets overgedragen."""
    env = make_env()
    obs = env.reset()

    bron = make_net(env, seed=0)
    doel = make_net(env, seed=999)          # bewust andere initialisatie
    assert not np.array_equal(greedy(bron, obs), greedy(doel, obs)), \
        "twee verse netwerken horen te verschillen, anders test dit niets"

    laad_warm_start(doel, bron.state_dict())
    assert np.array_equal(greedy(bron, obs), greedy(doel, obs))


def test_geladen_policy_geeft_dezelfde_logits():
    """Sterker dan gelijke acties: gelijke acties kunnen toeval zijn bij een
    argmax over 2162 opties."""
    env = make_env()
    obs = env.reset()
    bron = make_net(env, seed=1)
    doel = make_net(env, seed=2)

    laad_warm_start(doel, bron.state_dict())
    with torch.no_grad():
        a, _ = bron(torch.as_tensor(obs))
        b, _ = doel(torch.as_tensor(obs))
    assert torch.allclose(a, b)


def test_warm_start_werkt_over_tredes_heen():
    """Alle tredes delen dezelfde netwerkvorm (2162 acties, 18 kanalen), dus
    een checkpoint van B.001 hoort zonder migratie op B.002 te passen. Gaat
    dit ooit stuk, dan is de ladder niet meer één leertraject."""
    a, b = make_env("B.001"), make_env("B.013")
    assert (a.n_actions, a.n_channels) == (b.n_actions, b.n_channels)

    bron = make_net(a, seed=3)
    doel = make_net(b, seed=4)
    laad_warm_start(doel, bron.state_dict())

    obs = b.reset()
    assert np.array_equal(greedy(bron, obs), greedy(doel, obs))


# ------------------------------------------------------- foutmeldingen

def test_verkeerde_actieruimte_geeft_een_leesbare_fout():
    """Een shape-mismatch mag geen cryptische torch-fout geven -- dan gaat
    er een uur in zitten voordat iemand aan migrate.py denkt."""
    env = make_env()
    bron = ActorCritic(env.n_channels, env.n_actions + 7,
                       env.cfg.height, env.cfg.width)
    doel = make_net(env)

    with pytest.raises(ValueError, match="past niet op dit netwerk"):
        laad_warm_start(doel, bron.state_dict())


def test_ontbrekende_lagen_geven_een_fout():
    env = make_env()
    bron = make_net(env)
    state = {k: v for k, v in bron.state_dict().items()
             if not k.startswith("critic")}
    with pytest.raises(ValueError, match="mist lagen"):
        laad_warm_start(make_net(env), state)


# ------------------------------------------------------------ trainen

def test_train_begint_bij_de_meegegeven_gewichten():
    """Eén korte iteratie: de gewichten moeten van de warm start komen en
    niet van een verse initialisatie."""
    from factosim.train.ppo import PPOConfig, train

    env = make_env(n_envs=8)
    bron = make_net(env, seed=7)
    voor = bron.state_dict()["actor.bias"].clone()

    cfg = PPOConfig(total_steps=8 * env.build_steps, update_epochs=1,
                    num_minibatches=1, policy_seed=123)
    net, _ = train(env, cfg, device="cpu", init_state=bron.state_dict())

    na = net.state_dict()["actor.bias"]
    # niet identiek (er is getraind), maar wel in de buurt na één update --
    # een vers netwerk zou hier ver vandaan liggen
    assert torch.allclose(voor, na, atol=0.5)
