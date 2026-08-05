---
description: Sluit een werksessie af — werk todo, journal en handoff bij
---

Sessie-afsluiting:

1. Vat samen wat er deze sessie is gedaan.
2. Als er gemeten is: zet het resultaat in `docs/FINDINGS.md` (ook als het
   negatief was). Cijfers horen daar en nergens anders.
3. Als er iets besloten is: nieuwe `DEC-xx` in `.context/decisions.md`,
   met rationale. Beantwoorde open vragen `Q-xx` verplaatsen naar een DEC.
4. Werk `.context/todo.md` bij — afgerond afvinken, nieuw werk toevoegen.
5. Voeg een entry toe aan `.context/JOURNAL.md` volgens het template
   onderin dat bestand.
6. Werk `.context/session_handoff.md` bij: wat is er gedaan, waar zijn we
   gebleven, wat is de volgende actie, wat blokkeert.
7. Bij structurele wijzigingen ook `.context/CHANGELOG.md`.
8. Toon de bijgewerkte handoff als bevestiging.

Als er code is gewijzigd in `factosim/sim.py` of `env.py`: controleer dat
`python -m pytest` groen is voordat je afsluit, en meld het expliciet als
dat niet zo is.
