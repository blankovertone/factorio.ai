---
description: Sluit een werksessie af — werk todo, journal en decisions bij
---

Sessie-afsluiting. **Drie bestanden, meer niet** — elk met een eigen taak,
zodat dezelfde informatie nergens twee keer staat:

1. Vat samen wat er deze sessie is gedaan.
2. Als er gemeten is: zet het resultaat in `docs/FINDINGS.md` (ook als het
   negatief was). Cijfers horen daar en nergens anders.
3. Als er iets besloten is: nieuwe `DEC-xx` in `.context/decisions.md`, met
   rationale. Beantwoorde open vragen `Q-xx` verplaatsen naar een DEC.
4. Werk `.context/todo.md` bij — dat is **wat er nog open staat**:
   - afgerond werk afvinken of weghalen
   - de **volgende actie** bovenaan, zodat de volgende sessie weet waar te
     beginnen
   - onder §"Weten voor je verder gaat": wat er blokkeert of misleidt
5. Voeg een entry toe aan `.context/JOURNAL.md` volgens het template onderin
   dat bestand. Dat is **wat er gebeurd is** — de geschiedenis, inclusief
   wat niet werkte.
6. Toon de bovenste journal-entry plus de volgende actie als bevestiging.

Wat je **niet** doet: een aparte handoff of changelog schrijven. Die
bestonden en zijn opgeheven omdat ze dezelfde inhoud een derde en vierde keer
vastlegden. Waar we gebleven zijn = de bovenste journal-entry plus de
volgende actie in todo.

Als er code is gewijzigd in `factosim/sim.py` of `env.py`: controleer dat
`python -m pytest` groen is voordat je afsluit, en meld het expliciet als
dat niet zo is.
