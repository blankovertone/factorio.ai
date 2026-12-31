# Metingen

Elke meting heeft een datum en een commando of test. Tegenvallers horen er ook
bij. F1 t/m F58 (augustus): `archief/2026-08/docs/FINDINGS.md`.

## F59 — Snelheid van het echte spel met één kleine keten

**2026-12-31** · vaste pc, één server · `python -m game.meet`

| Wat | Tijd |
|---|---|
| Toestand lezen | 0,6 ms |
| Veld resetten | 2,0 ms |
| Reset + `drill → furnace → kist` bouwen | 6,1 ms |
| Hetzelfde + 1 minuut speltijd (3600 ticks) | 294 ms |
| 10 minuten speltijd (36 000 ticks) | 2857 ms |

Dat is ongeveer 12 600 ticks per seconde, of 210× realtime. Een eerdere losse
test op een andere manier gaf 395×; het verschil is niet onderzocht. **Niet
gemeten:** grotere fabrieken en meerdere servers tegelijk (todo stap 3).

## F60 — Dezelfde acties geven hetzelfde resultaat

**2026-12-31** · `tests/spel/test_ketens.py`

Twee ketens, elk 50 keer gereset, gebouwd en 900 ticks gedraaid: de toestand
was telkens exact gelijk.
