---
description: Start een werksessie — lees context en geef een status
---

Sessie-start routine:

1. Lees `CLAUDE.md`, `.context/todo.md` en de **bovenste entry** van
   `.context/JOURNAL.md`.
2. Draai `python scripts/demo.py` als snelle sanity check dat de simulator
   nog klopt (verwacht: 24 platen na 1200 ticks, referentie F1). Meld het als
   het afwijkt — dan is er iets stuk en heeft verder werken geen zin.
3. Geef een beknopt overzicht:
   - Waar we gebleven zijn (de bovenste journal-entry)
   - De volgende actie plus top 3 openstaande taken (uit todo.md)
   - Openstaande vragen Q-xx uit `.context/decisions.md` die nog blokkeren
4. Vraag: "Waar wil je vandaag aan werken?"

Houd het kort — max 10 regels vóór de vraag.
