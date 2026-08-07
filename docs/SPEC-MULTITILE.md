# Spec — entiteiten krijgen echte groottes (Q10)

**Status:** ✅ goedgekeurd 2026-08-07 (S43–S45 beslist). Wordt gebouwd.

Dit is de uitwerking van **Q10**, open sinds sessie 3. Nu de viewer sprites
toont is het direct zichtbaar: de simulator tekent een mining drill als één
vakje, terwijl hij er negen beslaat.

**Lees dit als de R-regels:** alles is genummerd als **S-xx**. Reageer per
nummer — *"S7 klopt niet, want …"*. Er verandert geen regel code voordat dit
is goedgekeurd; dat is de afspraak uit
[`CURRICULUM.md`](CURRICULUM.md) §"Hoe een trede tot stand komt", die vorige
sessie is geschonden en daarna aangescherpt.

Bronnen: [`FACTORIO-DATA.md`](FACTORIO-DATA.md) §Groottes (geverifieerd op de
wiki) en [`SPELREGELS.md`](SPELREGELS.md) N1, N4, N7, N10, N15.

---

## 1. Wat er níét verandert

Eerst het goede nieuws, want dat bepaalt hoe duur dit is.

| | |
|---|---|
| **S1** | De **actieruimte blijft 2162**. Eén actie plaatst de hele footprint, hoe groot ook — dat is hoe het spel het doet (N15). Een 3×3-drill kost dus één beurt, geen negen, en het bouwbudget van 6 of 24 beurten blijft betekenen wat het nu betekent. |
| **S2** | ~~De observatie blijft 18 kanalen.~~ **Herzien bij S44: 18 → 19.** Een multi-tile entiteit vult meer cellen in de one-hot-lagen, en er komt één kanaal bij dat de uitvoertegel van elke machine aanwijst. |
| **S3** | ~~Bestaande v2-checkpoints laden gewoon.~~ **Herzien bij S44:** het extra kanaal verandert de eerste conv-laag, dus er is wél een migratie nodig. Die bestaat al: `migrate.py` vult een nieuw kanaal met gewicht nul, precies zoals bij v1→v2. Kosten dus laag, maar niet nul. |
| **S4** | `encode()` en `decode()` blijven ongewijzigd. De cel in een actie is voortaan het **ankerpunt** van de footprint. |
| **S5** | Belt, inserter en chest blijven 1×1. Die klopten al. |

## 2. De groottes

| | Entiteit | Nu | Wordt |
|---|---|---|---|
| **S6** | Transport belt | 1×1 | 1×1 — ongewijzigd |
| **S7** | Inserter | 1×1 | 1×1 — ongewijzigd |
| **S8** | Wooden chest | 1×1 | 1×1 — ongewijzigd |
| **S9** | Stone furnace | 1×1 | **2×2** |
| **S10** | Electric mining drill | 1×1 | **3×3** |
| **S11** | Assembling machine 1 | 1×1 | **3×3** |

**S12** — De groottes verschillen onderling (3×3, 2×2, 3×3). Uitlijning wordt
daarmee zelf onderdeel van het probleem, en dat is precies wat een speler ook
doet (N7).

## 3. Het anker — de kern van de wijziging

Een entiteit die negen cellen beslaat mag niet negen keer produceren. Daarom:

| | |
|---|---|
| **S13** | Er komt één array bij: `anker`, vorm `(N, H, W)`, int32. Voor elke cel de **platte index van de ankercel** van de entiteit die er staat, of −1 als de cel leeg is. |
| **S14** | `ent` en `dirn` staan op **alle** tegels van de footprint. Daardoor blijven bezettingscontrole en observatie werken zonder uitzonderingen. |
| **S15** | `timer`, `buf_in` en `buf_out` staan **alleen op de ankercel**. Dat is de enige plek waar productie gebeurt. |
| **S16** | Machinelogica draait op het masker `anker == eigen index`. Blijft volledig vectorieel: geen loop over N, geen loop over footprints. |
| **S17** | Het anker is de **linkerbovenhoek** van de footprint. Eén conventie voor alle groottes; een middenpunt bestaat niet voor een 2×2 en twee conventies naast elkaar is een bug die op je wacht. |

## 4. Plaatsen

| | |
|---|---|
| **S18** | Een plaatsing is geldig als **alle** tegels van de footprint binnen het bord vallen én leeg zijn. |
| **S19** | Extra voor de drill: **minstens één hoektegel van de 3×3 ligt op erts.** Dat is de regel uit N1, bevestigd 2026-08-07. |
| **S20** | Het echte spel is ruimer — daar volstaat erts ergens in het **5×5-mijngebied**. Dat nemen we bewust niet over: strenger dan het spel is de veilige kant (DEC-14), en het scheelt exploratieruimte tijdens de training. |
| **S21** | Gevolg voor de randen: een 3×3 kan niet met zijn anker op de laatste twee rijen of kolommen. Van de 144 cellen zijn er nog 100 bruikbaar als anker voor een 3×3 en 121 voor een 2×2. Dat maakt een deel van de actieruimte permanent illegaal — meten wat dat met `illegal_rate` doet (F10). |

## 5. De outputtegel van de drill

| | |
|---|---|
| **S22** | De output is het **midden van één zijde**, en de rotatie bepaalt welke zijde (N10). Niet meer "de cel voor me". |
| **S23** | Formule bij anker `(y,x)` en grootte `(h,w)`: noord → `(y-1, x+w//2)` · oost → `(y+h//2, x+w)` · zuid → `(y+h, x+w//2)` · west → `(y+h//2, x-1)`. |
| **S24** | Voor 1×1 valt dat terug op precies het huidige gedrag. Dat is geen toeval maar het criterium: de formule moet de bestaande sim reproduceren zodra alle groottes 1×1 zijn. |
| **S25** | Wijst de output buiten het bord, dan levert de drill niets af — zoals nu (R4). |

## 6. Inserters en multi-tile machines

| | |
|---|---|
| **S26** | Een inserter kijkt naar de cel achter en voor zich. Hoort die cel bij een multi-tile machine, dan wordt via `anker` doorverwezen naar de ankercel om bij `buf_in` / `buf_out` te komen. |
| **S27** | Gevolg: een inserter kan een 2×2-furnace vanaf **elk van zijn vier zijden** bedienen, zolang hij tegen een footprint-tegel aan staat. Dat is ook hoe het spel werkt. |
| **S28** | De regel "nooit uit een drill pakken" (N9) blijft. Een drill duwt alleen op zijn eigen outputtegel. |

## 7. Wat dit met de tredes doet

**S29** — De ertsketen van B.001 verschuift, maar past ruim. Met de drill
verankerd op `(6,1)` beslaat hij rijen 6–8, kolommen 1–3, en zijn output ligt
op `(7,4)` — dus de keten loopt nog steeds over rij 7:

```
rij 6:  D D D
rij 7:  D D D  b> b> b> b> b>  i→  C
rij 8:  D D D
```

**S30** — De plaatketen past **precies**, en dat is bewust (jouw keuze om
12×12 te houden):

```
drill 3  +  belts n  +  inserter 1  +  furnace 2  +  inserter 1  +  kist 1  =  8 + n
```

Op 12 kolommen blijft daarmee ruimte voor **maximaal 4 belt-tegels**. De
ertsketen heeft meer lucht: tot 7 belts. Positiekeuze wordt daarmee
zwaarwegend in plaats van vrijblijvend.

**S31** — `_keten()` in `tasks.py` moet de drill als blok plaatsen en het
uitvoerpunt berekenen in plaats van aan te nemen dat het de buurcel is. De
rest van de keten (belts, inserter, chest) blijft 1×1 en verandert niet.

**S32** — `ScriptedAgent` volgt het doelplan van de trede, dus die past zich
vanzelf aan zolang `doelplan` klopt. Geen tweede kopie van de layout.

## 8. Wat er ongeldig wordt

**S33** — Dit is een andere wereld. Deze metingen vervallen en moeten opnieuw:

| Meting | Waarom |
|---|---|
| F1 — 23 platen | de furnace wordt 2×2, de demo-keten verschuift |
| F3 / F13 — alle vloeren | andere geometrie, andere kans dat random raak plaatst |
| `experiments/traces/` | alle 13 tredes opnieuw genereren |
| F5, F11, F12 | al historisch; blijven staan als "zoals het toen was" |

**S34** — Er is **niets getraind op v2**, dus er gaat geen trainingsresultaat
verloren. Dat is de reden om dit nú te doen en niet na de eerste runs.

## 9. Wat er getest wordt

| | |
|---|---|
| **S35** | Met alle groottes op 1×1 gedraagt de sim zich **bit-identiek** aan nu. Dat is de belangrijkste test: hij scheidt "de wereld is veranderd" van "de implementatie is stuk". |
| **S36** | Een 3×3-drill bezet negen cellen, produceert één keer per `drill_ticks`, en houdt zijn buffer op één plek. |
| **S37** | Overlappende plaatsing wordt geweigerd, ook als alleen een hoek overlapt. |
| **S38** | De outputtegel klopt voor alle vier de richtingen, en de drill duwt daar en nergens anders. |
| **S39** | Een inserter bedient een 2×2-furnace vanaf alle vier de zijden. |
| **S40** | Een drill met zijn output buiten het bord levert niets. |
| **S41** | De hele bestaande suite (154) blijft groen of wordt aantoonbaar aangepast omdat de wereld veranderde — niet omdat de test toevallig faalde. |

## 10. Wat er níét in zit

**S42** — Bewust buiten deze wijziging, om hem behapbaar te houden:

- het **5×5-mijngebied** van de drill (S20)
- stroom, brandstof, vervuiling
- bouwkosten en slopen (V2, V10 — daar zit F5.2, niet in de groottes)
- een groter bord; 12×12 blijft, groter is een latere as voor andere tests
- een extra observatiekanaal dat aanwijst wélke cel het anker is

## 11. Beslist door Koen, 2026-08-07

**S43 — Het ertsveld blijft 2×2.** ❌ Mijn voorstel voor 3×3 is afgewezen.

Gemeten wat dat betekent voor de bewegingsvrijheid van de drill onder de
hoekregel (S19), op een 12×12 bord:

| Ertsveld | Legale ankerposities voor een 3×3-drill |
|---|---|
| **2×2 (blijft)** | **12** |
| 3×3 (afgewezen) | 20 |

Twaalf is ruim genoeg voor de variabele tredes. En de vaste opzet blijft
werken: anker `(6,1)` is legaal via hoek `(8,1)`, met zijn uitvoertegel op
`(7,4)` — de ertsketen loopt dus nog steeds over rij 7, precies zoals in S29.

**S44 — De agent krijgt te zien waar een machine uitvoert.** ✅

Koens redenering: hij hoeft dat niet uit te proberen, hij weet waar het erts
eruit komt.

*Uitwerking, en dit wijkt af van hoe S44 letterlijk gesteld was.* Ik zet er
**geen anker-kanaal** in maar een **uitvoertegel-kanaal**:

- de ankercel is al af te leiden uit de vorm — het is de linkerbovenhoek van
  een aaneengesloten blok, en dat ziet een CNN met twee 3×3-lagen gewoon
- de **uitvoertegel** is dat niet: die volgt uit anker + richting + grootte +
  de zijde-middenformule (S23), en dat is precies de rekensom die we de agent
  niet willen laten ontdekken
- het is ook letterlijk wat Koen beschrijft: *waar komt het erts eruit*

Kosten: observatie 18 → 19 kanalen, dus S2 en S3 hierboven zijn herzien. De
migratie bestaat al.

**S45 — Furnace en assembler gaan in dezelfde stap mee.** ✅ Alle drie de
groottes tegelijk; de ankerconstructie is het werk, de tabel erbij is een regel.

---

*Na goedkeuring: dit document wordt de wijziging, daarna verhuist de inhoud
naar `ARCHITECTURE.md` §Entiteiten en `SPELREGELS.md` (R0, R6, R8, R33, R34)
en komt er een DEC-16 in `.context/decisions.md`.*
