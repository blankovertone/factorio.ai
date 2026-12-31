"""PPO, CleanRL-stijl, op de batched env.

Het enige echte verschil met CleanRL's `ppo.py`: er zit geen VecEnv-wrapper
omheen. `FactoEnv` geeft al `(N, C, H, W)` terug, dus de rollout-buffer
indexeert direct op die N-dimensie en de "N environments" zijn nooit N
processen geweest. Zie docs/ARCHITECTURE.md.

Wat je logt is belangrijker dan de hyperparameters. `mean_reward` zegt bijna
niets bij een reward die meestal nul is -- `frac_nonzero` is hier de
metriek die telt, en `illegal_rate` is je vroege waarschuwing dat de policy
de plaatsingsregels niet oppikt (rl-experiment/SKILL.md §5).
"""

from dataclasses import asdict, dataclass

import numpy as np
import torch
import torch.nn as nn
import torch.optim as optim

from ..env import EERSTE_PLAATSING, N_GERICHT, N_ONGERICHT

# Zoveel logits hangen er aan één cel: drie gerichte types x vier richtingen,
# plus drie ongerichte. Precies de indeling van env.encode().
N_PER_CEL = N_GERICHT * 4 + N_ONGERICHT          # 15


@dataclass
class PPOConfig:
    """Alle hyperparameters. Gaat integraal de config.json van een run in --
    een run die je niet kunt reproduceren is geen resultaat."""

    total_steps: int = 2_000_000
    num_steps: int = 0          # 0 = één rollout is precies één episode
    lr: float = 2.5e-4
    anneal_lr: bool = True
    gamma: float = 0.99
    gae_lambda: float = 0.95
    update_epochs: int = 4
    num_minibatches: int = 4
    clip_coef: float = 0.2
    ent_coef: float = 0.01
    vf_coef: float = 0.5
    max_grad_norm: float = 0.5
    norm_adv: bool = True
    target_kl: float = 0.0      # 0 = uit
    channels: tuple = (32, 64)
    # Actor-head: Linear(c2*H*W -> n_actions) of een conv over de
    # cellen. De conv deelt gewichten tussen cellen en werkt op elk
    # bord; de Linear zit aan 12x12 vast. Zie ActorCritic.
    conv_head: bool = False
    # Dilated lagen vóór de actor-conv. Leeg = één 3x3, receptief veld 7 --
    # en dat is kleiner dan het bord, waardoor de kop blind is voor alles
    # verderop (F43: exact 0 % zodra het doel 2 rijen weg ligt). (2, 4) tilt
    # het naar 19 en dekt daarmee een 12x12 bord volledig.
    head_dilations: tuple = ()
    policy_seed: int = 0        # los van Config.seed, die stuurt de sim


class ActorCritic(nn.Module):
    """Twee conv-lagen en twee koppen. Voor 12x12 is dat genoeg -- het
    exploratieprobleem is hier de bottleneck, niet de capaciteit (F3).

    De action-head is één softmax over `env.n_actions` (2162 op 12x12,
    formaat v2). Dat is bewust dom en bewust tijdelijk: de gefactoriseerde
    head staat in fase 2, en die verandert de vorm van deze laag.

    Verandert de actieruimte of het aantal observatiekanalen, dan past een
    ouder checkpoint niet meer op dit netwerk. Zie `migrate.py` -- die zet
    v1-gewichten om in plaats van ze weg te gooien.
    """

    def __init__(self, n_channels, n_actions, h, w, channels=(32, 64),
                 conv_head=False, head_dilations=()):
        super().__init__()
        c1, c2 = channels
        # Geen Flatten in de body: de conv-head heeft de ruimtelijke vorm
        # nodig. De parameters zitten op index 0 en 2 en Flatten had er geen,
        # dus oude checkpoints laden hier gewoon op.
        self.body = nn.Sequential(
            nn.Conv2d(n_channels, c1, 3, padding=1), nn.ReLU(),
            nn.Conv2d(c1, c2, 3, padding=1), nn.ReLU(),
        )
        self.conv_head = conv_head
        if conv_head:
            # Eén 3x3-kernel per (type, richting), gedeeld over alle cellen.
            # Daarmee blijft de translatie-equivariantie van de body overeind
            # die Flatten + Linear juist weggooit: "een gat vullen" is dan
            # dezelfde bewerking op elke cel in plaats van 144 losse dingen.
            #
            # 8.640 parameters tegen 19,9M -- en, belangrijker voor later:
            # deze kop werkt op ELK bord. De Linear-kop is aan 12x12 vast
            # geklonken, dus daar is opschalen een compleet nieuw netwerk.
            if head_dilations:
                # Dilated lagen groeien het receptieve veld exponentieel in
                # plaats van met 2 per laag: (2, 4) geeft 19 en dekt daarmee
                # een 12x12 bord helemaal. Zonder dit ziet elke logit 7x7 en
                # bestaat de rest van het bord niet voor hem (F43).
                lagen = []
                for d in head_dilations:
                    lagen += [nn.Conv2d(c2, c2, 3, padding=d, dilation=d),
                              nn.ReLU()]
                lagen.append(_init(nn.Conv2d(c2, N_PER_CEL, 3, padding=1),
                                   std=0.01))
                self.actor_ruimte = nn.Sequential(*lagen)
            else:
                # Kale Conv2d en geen Sequential van één laag: anders heten de
                # gewichten `actor_ruimte.0.weight` en past het E1-checkpoint
                # niet meer.
                self.actor_ruimte = _init(nn.Conv2d(c2, N_PER_CEL, 3,
                                                    padding=1), std=0.01)
            # NOOP en KLAAR hangen aan geen enkele cel, dus die komen uit
            # gemiddelde features -- ook dat is bordonafhankelijk.
            self.actor_speciaal = _init(nn.Linear(c2, EERSTE_PLAATSING),
                                        std=0.01)
        else:
            self.actor = _init(nn.Linear(c2 * h * w, n_actions), std=0.01)
        self.critic = _init(nn.Linear(c2 * h * w, 1), std=1.0)

    def forward(self, x):
        z = self.body(x)                       # (N, c2, H, W)
        plat = z.flatten(1)
        if self.conv_head:
            logits = naar_actievolgorde(self.actor_ruimte(z),
                                        self.actor_speciaal(z.mean((2, 3))))
        else:
            logits = self.actor(plat)
        return logits, self.critic(plat).squeeze(-1)

    def act_and_value(self, x, action=None, mask=None):
        logits, value = self(x)
        dist = torch.distributions.Categorical(logits=apply_mask(logits, mask))
        if action is None:
            action = dist.sample()
        return action, dist.log_prob(action), dist.entropy(), value


def receptief_veld(head_dilations=(), body_lagen=2):
    """Breedte van het receptieve veld van één actie-logit, in tegels.

    Elke 3x3-conv telt `2 * dilation` op. De body is twee gewone 3x3-lagen
    (RF 5), daarna de dilated lagen, daarna de uitvoerconv (+2).

    **Let op de factor twee.** Dit is de BREEDTE; het bereik naar één kant is
    `(rf - 1) // 2`. Voor een bord van 12 is dus RF 12 niet genoeg -- vanuit
    een hoekcel ligt de verste cel 11 tegels weg, en dat vraagt RF 23. Zie
    `bereik()`, en gebruik die en niet dit getal om te bepalen of een kop ver
    genoeg kijkt.

    Is het bereik kleiner dan de afstand tot het doel, dan is de kop **blind**
    -- precies wat F43 mat: exact 0 % zodra het doel twee rijen weg lag,
    terwijl hij binnen bereik 100 % haalde.
    """
    rf = 1 + 2 * body_lagen
    for d in head_dilations:
        rf += 2 * d
    return rf + 2


def bereik(head_dilations=(), body_lagen=2):
    """Hoeveel tegels naar ÉÉN kant een actie-logit kijkt.

    Dit is het getal dat telt bij de vraag "kan deze kop het doel zien". Op
    een bord van H x W moet het minstens `max(H, W) - 1` zijn om vanuit elke
    cel elke andere cel te bereiken.
    """
    return (receptief_veld(head_dilations, body_lagen) - 1) // 2


def naar_actievolgorde(ruimte, speciaal):
    """(N, 15, H, W) + (N, 2) -> (N, n_actions), in de volgorde van `env.encode()`.

    Dit is de plek waar een off-by-one de agent stil laat falen, dus hier
    staat geen eigen formule maar exact de indeling die `env.py` documenteert:

        a = 0, 1                        niets doen / klaar -- hangen niet aan
                                        een cel en komen uit `speciaal`
        a in [2, 2 + HW*12)             GERICHT, cel-major:
                                        2 + (cel * 3 + type) * 4 + richting
        a in [2 + HW*12, 2 + HW*15)     ONGERICHT, cel-major:
                                        2 + HW*12 + cel * 3 + type

    Twee dingen die fout gaan als je er niet op let. Ten eerste zijn het **twee
    aparte blokken**, niet vijftien logits per cel achter elkaar -- alle
    gerichte acties van het hele bord komen vóór de eerste ongerichte. Ten
    tweede is `Tensor.flatten` kanaal-major: dat zet k0 van elke cel achter
    elkaar, terwijl `encode()` cel-major is. Vandaar de permute.

    Kanaalindeling binnen `ruimte`: 0-11 gericht (`type * 4 + richting`, met
    type uit `GERICHT`), 12-14 ongericht (type uit `ONGERICHT`).

    Bewaakt door `test_conv_head_volgt_de_actievolgorde_van_encode`.
    """
    n = ruimte.shape[0]
    knip = N_GERICHT * 4
    gericht = ruimte[:, :knip].permute(0, 2, 3, 1).reshape(n, -1)
    ongericht = ruimte[:, knip:].permute(0, 2, 3, 1).reshape(n, -1)
    return torch.cat([speciaal, gericht, ongericht], dim=1)


def apply_mask(logits, mask):
    """Zet alles buiten het palette op de laagst mogelijke waarde.

    `-inf` zou hier fout zijn: de entropie rekent `p * log p` uit, en met een
    logit van -inf wordt dat `0 * -inf` = NaN. Dan stopt de training met een
    lege foutmelding in plaats van met een aanwijzing. `finfo.min` geeft
    dezelfde kans (exact nul na de softmax) en blijft een eindig getal.

    `mask` is (n_actions,) en broadcast over de batch -- het palette hoort bij
    de task, niet bij de wereld.
    """
    if mask is None:
        return logits
    return logits.masked_fill(~mask, torch.finfo(logits.dtype).min)


def laad_warm_start(net, state, streng=True):
    """Gewichten van een vorige task in een vers netwerk zetten.

    Alle tasks van de basisladder delen dezelfde netwerkvorm (2162 acties,
    18 kanalen), dus dit is één `load_state_dict`. Verandert die vorm ooit,
    dan hoort dit met een duidelijke fout te stoppen en niet met een
    cryptische shape-mismatch -- vandaar de check vooraf.
    """
    eigen = net.state_dict()
    fout = [(k, tuple(v.shape), tuple(eigen[k].shape))
            for k, v in state.items()
            if k in eigen and v.shape != eigen[k].shape]
    if fout:
        regels = "\n".join(f"  {k}: checkpoint {a}, netwerk {b}"
                           for k, a, b in fout)
        raise ValueError(
            "checkpoint past niet op dit netwerk:\n" + regels +
            "\n\nDe actieruimte of de observatie is veranderd sinds dit "
            "checkpoint. Zie factosim/train/migrate.py.")
    ontbreekt = set(eigen) - set(state)
    if ontbreekt and streng:
        raise ValueError(f"checkpoint mist lagen: {sorted(ontbreekt)}")
    net.load_state_dict(state, strict=streng)
    return net


def _init(layer, std):
    """Kleine std op de action-head: begin dicht bij uniform, zodat de policy
    niet meteen op één willekeurige actie vastklapt."""
    nn.init.orthogonal_(layer.weight, std)
    nn.init.constant_(layer.bias, 0.0)
    return layer


def train(env, cfg: PPOConfig, device="cuda", on_iteration=None,
          init_state=None, opt_state=None, start_step=0, anneal_over=None):
    """Draai PPO en geef `(net, history, eindstand)` terug.

    `eindstand` bevat wat een **vervolg** nodig heeft: de optimizer-state en
    hoeveel env-steps er in totaal gedaan zijn. Zie `start_step` hieronder.

    `on_iteration(metrics: dict)` wordt na elke update aangeroepen -- daar
    hangt scripts/train.py zijn csv- en tensorboard-logging aan.

    `init_state` is een `state_dict` om mee te beginnen in plaats van een
    vers netwerk: de **warm start**. Dat is geen versnelling maar een
    voorwaarde -- op vier van de dertien tasks is de random vloer exact
    nul (F13), en daar is de gradient nul zolang je from scratch begint.

    De optimizer begint wél schoon. Adam's momenten horen bij de vorige
    task en de vorige reward-schaal; die meeslepen maakt de eerste updates
    onvoorspelbaar. Alleen de gewichten reizen mee.
    """
    torch.manual_seed(cfg.policy_seed)
    device = torch.device(device)
    # Waarover de lr uitdooft. Bij een vervolg komt dit uit het checkpoint,
    # zodat het schema van de EERSTE run doorloopt in plaats van opnieuw te
    # beginnen bij een hoger `--total-steps`.
    anneal_over = anneal_over or cfg.total_steps

    # Twee eisen die niet samen kunnen:
    #   "1M + 3M == 4M in één keer"  -> het schema van run 1 aanhouden
    #   "verlengen werkt"            -> lr > 0 voorbij dat totaal
    # Voorbij `anneal_over` is `1 - gedaan` negatief en klemt de lr op nul; een
    # resume van 1M naar 6M zou dan 5M steps met lr 0 draaien. Dat is geen
    # doorlopend schema maar een dode run, en hij faalt STIL.
    #
    # De schone route is `--anneal-over` bij de eerste run op het verwachte
    # eindtotaal zetten. Gebeurt dat niet, dan is dit het vangnet: houd de lr
    # constant op de waarde waar het oude schema stond. Continu, geen sprong
    # omhoog, en er wordt nog getraind.
    hervat_constant = cfg.total_steps > anneal_over
    if hervat_constant:
        # Ondergrens omdat het oude schema precies op nul geëindigd kan zijn;
        # zonder die grens is de terugval net zo dood. 5 % is een KEUZE, geen
        # meting -- als een verlenging hierop uitkomt is dat een aanwijzing
        # dat `--anneal-over` bij de eerste run te laag stond.
        vast_lr = max(cfg.lr * max(0.0, 1.0 - start_step / max(1, anneal_over)),
                      cfg.lr * 0.05)

    N = env.sim.N
    H, W = env.cfg.height, env.cfg.width
    T = cfg.num_steps or env.build_steps
    batch = N * T
    minibatch = batch // cfg.num_minibatches
    n_iters = max(1, (cfg.total_steps - start_step) // batch)

    net = ActorCritic(env.n_channels, env.n_actions, H, W, cfg.channels,
                      conv_head=cfg.conv_head,
                      head_dilations=tuple(cfg.head_dilations)).to(device)
    if init_state is not None:
        laad_warm_start(net, init_state)
    opt = optim.Adam(net.parameters(), lr=cfg.lr, eps=1e-5)
    if opt_state is not None:
        opt.load_state_dict(opt_state)

    # Hetzelfde masker in de rollout én in de update. Zou de update ongemaskerd
    # rekenen, dan slaat de log_prob-ratio nergens op: de noemer komt dan uit
    # een andere verdeling dan waaruit de actie getrokken is.
    #
    # Met een dynamisch masker verandert dat masker per wereld én per beurt,
    # dus dan moet het mee de buffer in -- precies zoals de acties zelf. Staat
    # het uit, dan blijft het één vector en verandert er niets aan de
    # geheugenkosten of aan de reproduceerbaarheid van eerdere runs.
    dyn = getattr(env, "dyn_masker", False)
    mask = None if dyn else torch.as_tensor(env.action_mask(), device=device)

    obs_buf = torch.zeros((T, N, env.n_channels, H, W), device=device)
    mask_buf = (torch.zeros((T, N, env.n_actions), dtype=torch.bool,
                            device=device) if dyn else None)
    act_buf = torch.zeros((T, N), dtype=torch.long, device=device)
    logp_buf = torch.zeros((T, N), device=device)
    rew_buf = torch.zeros((T, N), device=device)
    done_buf = torch.zeros((T, N), device=device)
    val_buf = torch.zeros((T, N), device=device)

    next_obs = torch.from_numpy(env.reset()).to(device)
    next_done = torch.zeros(N, device=device)
    global_step = start_step
    history = []

    for it in range(1, n_iters + 1):
        if cfg.anneal_lr:
            # Over `anneal_over`, niet over `cfg.total_steps`. Dat verschil
            # doet ertoe zodra je verlengt: `--resume` naar een hoger totaal
            # herrekent het schema, en dan SPRINGT de lr terug omhoog -- run 1
            # eindigt op ~0 en run 2 begint op 1,88e-4. Daardoor is "1M + 3M +
            # 2M" iets anders dan "6M in één keer", en waren de koud/warm-
            # vergelijkingen van 2026-08-09 geen enkele variabele.
            #
            # `anneal_over` reist mee in het checkpoint, dus een vervolg loopt
            # het oorspronkelijke schema uit in plaats van opnieuw te beginnen.
            if hervat_constant:
                opt.param_groups[0]["lr"] = vast_lr
            else:
                gedaan = global_step / max(1, anneal_over)
                opt.param_groups[0]["lr"] = cfg.lr * max(0.0, 1.0 - gedaan)

        illegal_sum, ep_returns, ep_nonzero = 0.0, [], []
        ep_klaar, ep_klaar_beurt = [], []
        geldig_som, geldig_n = 0.0, 0
        per_patroon = {}
        _pat = env.patronen()
        _namen = (_pat[1] if _pat else None) or []

        def patroon_naam(i):
            return _namen[i] if i < len(_namen) else str(i)
        ep_running = torch.zeros(N, device=device)

        # ---------------------------------------------------------- rollout
        for t in range(T):
            obs_buf[t] = next_obs
            done_buf[t] = next_done
            # Het masker hoort bij de wereldstaat waarin de actie gekozen is,
            # dus vóór env.step() ophalen -- daarna is het bord veranderd.
            if dyn:
                mask = torch.as_tensor(np.ascontiguousarray(
                    env.geldige_acties()), device=device)
                mask_buf[t] = mask
                geldig_som += float(mask.sum(dim=1).float().mean())
                geldig_n += 1
            with torch.no_grad():
                a, logp, _, v = net.act_and_value(next_obs, mask=mask)
            act_buf[t], logp_buf[t], val_buf[t] = a, logp, v

            obs, reward, dones, info = env.step(a.cpu().numpy())
            global_step += N
            # Alleen over de werelden die nog mochten plaatsen: anders daalt
            # illegal_rate doordat de policy stopt in plaats van doordat hij
            # beter plaatst (gemeten 2026-08-07).
            actief = int(info["mocht_plaatsen"].sum())
            illegal_sum += (float(info["illegal"].sum()) / actief) if actief else 0.0
            rew_buf[t] = torch.as_tensor(reward, device=device)
            ep_running += rew_buf[t]

            done = bool(dones[0])          # de env zet alle N tegelijk done
            if done:
                ep_returns.append(float(ep_running.mean()))
                scoorde = info["produced"] > 0
                ep_nonzero.append(float(scoorde.mean()))
                # Per deelprobleem, want het gemiddelde zegt HOEVEEL hij mist
                # en niet WELKE -- en op deze ladder is elk patroon in de
                # praktijk 0 % of 100 %.
                if _pat is not None:
                    ids = env.patronen()[0]
                    for p_id in np.unique(ids):
                        k = ids == p_id
                        per_patroon.setdefault(int(p_id), []).append(
                            float(scoorde[k].mean()))
                # Zegt hij dat hij klaar is, en hoe vroeg? Zonder deze twee
                # meet een klaar-bonus-experiment zijn eigen doel niet.
                zei = info["klaar_beurt"] > 0
                ep_klaar.append(float(zei.mean()))
                if zei.any():
                    ep_klaar_beurt.append(float(info["klaar_beurt"][zei].mean()))
                ep_running.zero_()
                obs = env.reset()
            next_obs = torch.from_numpy(obs).to(device)
            next_done = torch.full((N,), float(done), device=device)

        # -------------------------------------------------------------- GAE
        with torch.no_grad():
            _, next_value = net(next_obs)
            adv = torch.zeros_like(rew_buf)
            lastgaelam = 0.0
            for t in reversed(range(T)):
                if t == T - 1:
                    nonterminal, nextvalues = 1.0 - next_done, next_value
                else:
                    nonterminal, nextvalues = 1.0 - done_buf[t + 1], val_buf[t + 1]
                delta = rew_buf[t] + cfg.gamma * nextvalues * nonterminal - val_buf[t]
                lastgaelam = delta + cfg.gamma * cfg.gae_lambda * nonterminal * lastgaelam
                adv[t] = lastgaelam
            ret = adv + val_buf

        b_obs = obs_buf.reshape(batch, env.n_channels, H, W)
        b_act = act_buf.reshape(batch)
        b_logp = logp_buf.reshape(batch)
        b_adv = adv.reshape(batch)
        b_ret = ret.reshape(batch)
        b_val = val_buf.reshape(batch)
        b_mask = mask_buf.reshape(batch, env.n_actions) if dyn else None

        # ----------------------------------------------------------- update
        idx = np.arange(batch)
        clipfracs, approx_kl = [], torch.tensor(0.0)
        pg_loss = v_loss = entropy = torch.tensor(0.0)
        stop = False
        for _ in range(cfg.update_epochs):
            np.random.shuffle(idx)
            for start in range(0, batch, minibatch):
                mb = idx[start:start + minibatch]
                _, newlogp, ent, newval = net.act_and_value(
                    b_obs[mb], b_act[mb],
                    mask=b_mask[mb] if dyn else mask)
                ratio = (newlogp - b_logp[mb]).exp()

                with torch.no_grad():
                    approx_kl = ((ratio - 1) - (newlogp - b_logp[mb])).mean()
                    clipfracs.append(
                        ((ratio - 1.0).abs() > cfg.clip_coef).float().mean().item())

                mb_adv = b_adv[mb]
                if cfg.norm_adv:
                    mb_adv = (mb_adv - mb_adv.mean()) / (mb_adv.std() + 1e-8)

                pg_loss = torch.max(
                    -mb_adv * ratio,
                    -mb_adv * ratio.clamp(1 - cfg.clip_coef, 1 + cfg.clip_coef),
                ).mean()

                # value clipping, zoals CleanRL
                v_unclipped = (newval - b_ret[mb]) ** 2
                v_clipped = (b_val[mb] + (newval - b_val[mb]).clamp(
                    -cfg.clip_coef, cfg.clip_coef) - b_ret[mb]) ** 2
                v_loss = 0.5 * torch.max(v_unclipped, v_clipped).mean()

                entropy = ent.mean()
                loss = pg_loss - cfg.ent_coef * entropy + cfg.vf_coef * v_loss

                opt.zero_grad(set_to_none=True)
                loss.backward()
                nn.utils.clip_grad_norm_(net.parameters(), cfg.max_grad_norm)
                opt.step()

            if cfg.target_kl and approx_kl.item() > cfg.target_kl:
                stop = True
                break

        # Hoeveel acties het masker deze iteratie gemiddeld overliet. Met een
        # statisch masker is dat een constante; met `dyn_masker` verandert het
        # per beurt en is het precies de noemer die `entropy_norm` nodig heeft.
        if geldig_n:
            gem_geldig = geldig_som / geldig_n
        elif mask is not None:
            gem_geldig = float(mask.sum())
        else:
            gem_geldig = float(env.n_actions)

        y = b_ret.cpu().numpy()
        var_y = float(y.var())
        metrics = {
            "iteration": it,
            "global_step": global_step,
            "mean_reward": float(np.mean(ep_returns)) if ep_returns else float("nan"),
            "frac_nonzero": float(np.mean(ep_nonzero)) if ep_nonzero else float("nan"),
            "entropy": float(entropy.detach()),
            # Genormaliseerd op wat er te kiezen viel. Met `instroom` heeft een
            # beurt óf 4 bouwacties + noop + klaar (max ln 6), óf alleen noop +
            # klaar (max ln 2) -- en die mengverhouding hangt af van hoe snel
            # de policy klaar of dood is. De ruwe entropie vergelijkt daardoor
            # appels met peren tussen condities; deze niet.
            "entropy_norm": (float(entropy.detach()) / float(np.log(max(gem_geldig, 2)))
                             if gem_geldig > 1 else float("nan")),
            "n_geldig": gem_geldig,
            # Per deelprobleem, als de task ze kent. Kolomnaam `fn_N-1`,
            # `fn_O+0`, ... zodat `metrics.csv` meteen leesbaar is.
            **{f"fn_{patroon_naam(i)}": float(np.mean(v))
               for i, v in sorted(per_patroon.items())},
            # Met `dyn_masker` aan ís het masker de plaatsingsregel, dus dit
            # staat per definitie op nul en kan niets meer waarschuwen. Blijft
            # staan voor runs zonder masker.
            "illegal_rate": illegal_sum / T,
            "klaar_rate": float(np.mean(ep_klaar)) if ep_klaar else float("nan"),
            "klaar_beurt": (float(np.mean(ep_klaar_beurt)) if ep_klaar_beurt
                            else float("nan")),
            "policy_loss": float(pg_loss.detach()),
            "value_loss": float(v_loss.detach()),
            "approx_kl": float(approx_kl),
            "clipfrac": float(np.mean(clipfracs)) if clipfracs else 0.0,
            "explained_var": float("nan") if var_y == 0 else
                             1 - float(((y - b_val.cpu().numpy()) ** 2).mean()) / var_y,
            "lr": opt.param_groups[0]["lr"],
            "early_stop_kl": int(stop),
        }
        history.append(metrics)
        if on_iteration is not None:
            on_iteration(metrics)

    return net, history, {"optimizer": opt.state_dict(),
                          "steps_done": global_step,
                          "anneal_over": anneal_over}


def evaluate(env, agent_or_net, episodes=4, device="cuda", greedy=False):
    """Meet frac_nonzero van een policy of een scripted/random agent.

    Dezelfde functie voor beide, zodat baseline en resultaat gegarandeerd op
    dezelfde manier gemeten zijn -- anders vergelijk je twee getallen die
    niet vergelijkbaar zijn.
    """
    is_net = isinstance(agent_or_net, nn.Module)
    dyn = getattr(env, "dyn_masker", False)
    mask = (torch.as_tensor(env.action_mask(), device=device)
            if is_net and not dyn else None)
    nonzero, produced = [], []
    for _ in range(episodes):
        obs = env.reset()
        info = None
        for _ in range(env.build_steps):
            if is_net:
                if dyn:
                    mask = torch.as_tensor(np.ascontiguousarray(
                        env.geldige_acties()), device=device)
                with torch.no_grad():
                    logits, _ = agent_or_net(torch.from_numpy(obs).to(device))
                logits = apply_mask(logits, mask)
                a = (logits.argmax(-1) if greedy
                     else torch.distributions.Categorical(logits=logits).sample())
                a = a.cpu().numpy()
            else:
                a = agent_or_net.act(obs)
            obs, _, _, info = env.step(a)
        nonzero.append(float((info["produced"] > 0).mean()))
        produced.append(float(info["produced"].mean()))
    return {"frac_nonzero": float(np.mean(nonzero)),
            "mean_produced": float(np.mean(produced))}


def config_dict(cfg: PPOConfig):
    return asdict(cfg)
