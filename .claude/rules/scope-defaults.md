## Scope & schaal defaults

Als er geen schaal genoemd wordt, ga uit van deze defaults. Ze zijn gekozen
zodat een experiment op deze machine binnen een werksessie afrondt.

### Simulatie

| Parameter | Default | Waarom |
|---|---|---|
| Grid | 12×12 | curriculum-taken zijn hierop gebouwd |
| `n_envs` | 512 | doorvoer is vlak vanaf ~256 (F2); 512 geeft ~1,6 scorende episodes per batch op t1 |
| Seeds per experiment | 3 | één seed is een anekdote |
| Taak | `t1_gap` | tenzij anders gezegd — het enige punt waar random signaal geeft |

### Deliverables

| Soort | Omvang |
|---|---|
| Analyse van een probleem | 1 pagina, conclusie eerst |
| Nieuw doc in `docs/` | 2-5 pagina's, niet meer |
| Experimentverslag | README van ~15 regels + config.json |
| Test | Eén invariant per test, leesbaar boven compact |

### Scope-principe

**"Meet eerst, bouw daarna"** — de vraag is nooit "wat zouden we kunnen
bouwen", maar "welke meting weten we nu niet die het volgende zou bepalen".

Concreet: bij een voorstel voor nieuwe functionaliteit, check eerst welke
fase in `docs/ROADMAP.md` het raakt. Zit het in een latere fase, zeg dat —
en waarom de huidige fase eerst af moet.

### Bewust niet doen (uit ROADMAP §Wat we bewust NIET doen)

- Direct trainen op t4
- Rust/numba voordat de logica vaststaat
- Echte spelconstanten voordat het leert
- Sprites voordat er iets te tonen is
- Meer dan één variabele per experiment
