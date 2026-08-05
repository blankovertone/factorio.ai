---
description: Zet een RL-experiment op volgens de projectprocedure
argument-hint: [korte beschrijving van wat je wil testen]
---

Zet een experiment op voor: $ARGUMENTS

Volg de procedure in `.claude/skills/rl-experiment/SKILL.md`. Kort:

1. **Formuleer de hypothese** in één zin, falsifieerbaar. Niet "kijken of
   het beter wordt" maar "X verhoogt frac_nonzero op t1 boven Y".
2. **Benoem de baseline** waartegen je meet. Zonder baseline geen conclusie.
3. **Check: is er precies één variabele?** Twee wijzigingen = geen conclusie.
   Zeg het als de vraag impliciet twee dingen tegelijk verandert.
4. **Maak `experiments/<datum>-<slug>/`** met `config.json` (alle
   hyperparameters + seeds + git-hash als er een repo is) en `README.md`
   met hypothese en baseline.
5. **Draai over minstens 3 seeds.** Eén seed is een anekdote.
6. **Schrijf het resultaat weg** — ook als de hypothese sneuvelt. Een
   negatief resultaat dat je niet opschrijft ga je herhalen.
7. **Regel in `docs/FINDINGS.md` §F5** + entry in `.context/JOURNAL.md`.

Vraag door als de hypothese niet scherp is. Begin niet met code schrijven
voordat stap 1 t/m 3 rond zijn.
