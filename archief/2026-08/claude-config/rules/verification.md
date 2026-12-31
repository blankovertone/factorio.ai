## Verification-First

**Principe: "never assume, always verify"** — en in een RL-project is de
verleiding om te gokken groter dan waar dan ook, omdat je nooit precies
weet waarom iets niet leert.

### Per vraagtype

| Type | Aanpak | Voorbeeld |
|---|---|---|
| Feit over de code | Lees het bestand | "Hoeveel obs-kanalen?" → tel ze in `env.py` |
| Feit over gedrag | Draai het | "Blokkeert de belt?" → schrijf een test |
| Performance-claim | Meet het | "Is dit sneller?" → `bench.py`, geen intuïtie |
| Leert het? | Baseline + meerdere seeds | nooit uit één run concluderen |
| Ontwerpkeuze | Bronnen + interpretatie | lees `docs/`, dan concludeer |
| Mening | Direct antwoord | "wat vind je van X?" |

### Red flags — stop en verifieer

- "waarschijnlijk", "ongeveer", "meestal" bij een concrete vraag
- Een getal zonder commando erbij
- Een conclusie uit één seed of één run
- "Het leert nu beter" na twee tegelijk doorgevoerde wijzigingen
- Tegenstrijdige info tussen `docs/` en de code → **de code wint**, en het
  document wordt bijgewerkt

### Specifiek voor deze simulator

Voordat je concludeert dat een agent iets niet kan leren, controleer eerst
dat de environment het toelaat:

1. Kan een **mens** het oplossen? Bouw het handmatig in een scriptje met
   `sim.place()` en render het. Levert dat geen reward op, dan is de env
   stuk, niet de agent.
2. Is de reward **niet-nul** voor de random baseline? Zo niet, dan is er
   geen gradient en is geen enkele hyperparameter de oorzaak (zie F3).
3. Klopt de **actie-decodering**? `env.decode()` moet de exacte inverse
   zijn van de encoding — een off-by-one daar laat een agent stil falen.

Die drie eerst, altijd, voordat je aan learning rates gaat draaien.

### Bij twijfel

Check de primaire bron (code > `docs/FINDINGS.md` > `docs/` > README).
Nog steeds onduidelijk → vraag het. Liever één vraag extra dan een
verkeerde aanname die drie uur training kost.
