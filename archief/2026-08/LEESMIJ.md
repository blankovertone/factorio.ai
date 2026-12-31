# Archief augustus 2026

Het eerste concept: een eigen mini-simulator (`factosim/`), een RL-agent die
tegel voor tegel belts legt, en een begin van een planlaag (`architect/`).

**Oud materiaal, hoogstens referentie (DEC-27).** Nieuwe code importeert hier
niets uit en bouwt er niet op verder.

- Wat er gemeten is: `docs/FINDINGS.md` (F1 t/m F58)
- Verslag per sessie en oude beslissingen: `.context/`
- Tests draaien, vanuit deze map: `..\..\.venv-x64\Scripts\python.exe -m pytest`
- `CLAUDE-2026-08.md` en `claude-config/` zijn hernoemd zodat Claude ze niet
  meer automatisch laadt. Sommige links in oude teksten kloppen daardoor niet

## Wat we eruit meenemen

1. Er is nooit tegen het echte spel getest. Nu beginnen we daar.
2. De agent leerde hoe hij A met B verbindt, niet waarom iets nodig is.
3. Runs waren vaak te kort en op één seed; conclusies kwamen te snel.
4. Meet altijd vooraf wat willekeurig spelen en een script halen.
