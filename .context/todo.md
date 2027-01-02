# TODO — Factorio.AI

**Laatste update:** 2027-01-01 · **Fase:** nieuwe start (DEC-27)
**Volgende actie:** netwerk 1 is geslaagd (F95). L2 lukt met één seed (F96). Koen beslist: seed 1 en 2 ook trainen, en het voorstel voor red science

**Doel:** een neuraal netwerk dat Factorio 1.1 zelfstandig speelt tot de
raket. Het bouwt zelf en weet waarom iets nodig is.

**Zo werken we met deze lijst**
- Van boven naar onder. Een stap begint pas als "Klaar als" van de vorige
  gehaald is, met bewijs (test of meting)
- Nieuwe ideeën komen onder "Later", niet ertussen
- Leertaken: eerst uitschrijven en aan Koen tonen, dan pas bouwen
- Oude lijst: `archief/2026-08/.context/todo.md`

---

## Stap 0 — Klaarzetten

- [x] 0.1 Factorio 1.1.110 server in Ubuntu (`~/factorio-1.1`), verbinding
      getest met één drill
- [x] 0.2 Nieuwe todolijst, werkbord en keuzes vastgelegd
- [x] 0.3 Augustus naar `archief/2026-08/`, projectregels herschreven, gecommit
- [x] 0.4 Tellers onderaan het scherm aangezet

**Klaar als:** `git status` leeg is.

## Stap 1 — Verbinding met het spel

- [x] 1.1 Map `game/`: server starten en stoppen, commando sturen, antwoord
      lezen, duidelijke fout als iets misgaat
- [x] 1.2 Map resetten naar een vaste beginsituatie
- [x] 1.3 Tests, los van de gewone tests (ze hebben de server nodig)
- [x] 1.4 Meekijken via `localhost:34197`, als toeschouwer met vrije camera
- [x] 1.5 Snelheid gemeten (F59)

**Klaar als:** 100 keer resetten zonder fout, en dezelfde acties geven telkens
hetzelfde resultaat.

## Stap 2 — Basis bouwen met een script (geen AI)

- [x] 2.1 Acties: plaatsen, weghalen, vullen, tijd laten lopen
- [x] 2.2 Toestand lezen: wat staat waar, wat zit erin, waarom staat het stil
- [x] 2.3 `drill → kist`
- [x] 2.4 `drill → belt → kist`
- [x] 2.5 `drill → furnace → kist`, met coal
- [x] 2.6 Hetzelfde op 10 verschillende kaarten

**Klaar als:** het script 2.5 op alle 10 kaarten haalt. Dan volstaan de acties
en hebben we een bovengrens.

## Stap 3 — Waar trainen we?

- [x] 3.1 Snelheid gemeten met een grotere fabriek, en als we vaak uitlezen (F63)
- [x] 3.2 Gemeten met meerdere servers tegelijk (F63)
- [x] 3.3 Koen koos het echte spel (DEC-30)

**Klaar als:** er een DEC staat, gebaseerd op metingen.

## Stap 4 — Eerste leertaak: "wat ontbreekt er?"

- [x] 4.1 Taak uitgeschreven en goedgekeurd door Koen (DEC-28):
      `docs/leertaken/L1-wat-ontbreekt-er.md`
- [x] 4.1a Script ook voor copper, stone en coal (Koen), op grasveld en kaarten.
      Opdracht wordt: lever ore, coal, stone of platen van dit soort
- [x] 4.1a2 Keten met belt en furnace, ook op de tien kaarten (Koen: daar lagen nog
      geen belts)
      Tien ketens naast elkaar op de kijkserver, nagekeken door Koen (2026-12-31)
- [x] 4.1b Acties erbij: boom weghalen, chest leegmaken
- [x] 4.1c Sneller: minder vaak vragen of de server klaar is, en elke server een
      eigen core. Eerst alle speltests ermee draaien
- [x] 4.1d Spelregels van de taak: fouten maken, opdracht, acties, beloning, met
      het script dat elke fout oplost
- [x] 4.2 Willekeurige keuzes en het script meten (vloer en plafond)
- [x] 4.2b Verspilling kost punten, en brede hindernissen (DEC-31); script en meting
      aangepast (F70). Koen kijkt nog na op de kijkserver
- [x] 4.2b2 Omweg met gewone belts (Koen, DEC-34); underground enkel om ergens
      onderdoor te gaan. Opnieuw gemeten (F72); Koen kijkt nog na
- [x] 4.2c Staal als keten met een script (Koen): ijzer twee keer door een furnace,
      3 per minuut (F73)
- [x] 4.2c2 Staal en stone bricks in de oefening, als examen (DEC-35): script, fouten
      en een passende toets (F76)
- [ ] 4.2d Recepten, snelheden en bouwkost uit het spel lezen en aan de AI tonen
      (DEC-32). De AI ziet al hoeveel stappen iets van het product af is; machine,
      aantallen en tijd nog niet. Dezelfde gegevens dienen voor 4B.1
- [x] 4.3 Netwerk eerst het script laten nadoen: gehaald op het grasveld, 3 seeds (F80)
- [x] 4.2e Oefening en script op echte kaarten, L1 trede 3 (F78)
- [x] 4.2f Twee fouten tegelijk, L1 trede 4: oefening en script (F79)
- [ ] 4.3c Netwerk op echte kaarten: zonder kliffen (DEC-38) 98 tot 99%, zonder extra training (F85). Nog te zwak: erts op en geen fout
- [ ] 4.3d Assemblers in de weg, L1 trede 5 (DEC-37): oefening en script klaar. Seed 0 bijgetraind: echte kaarten 720 van 720, verspringend 41 van 60 (F87)
- [x] 4.3b Examen op bricks en staal, zonder erop te trainen (DEC-35): F81
- [ ] 4.4 Daarna verbeteren met RL, 3 seeds
- [ ] 4.5 Begrip toetsen op situaties die het nooit zag: al genoeg ijzer,
      brandstof weg, ander doel

**Klaar als:** het netwerk op nieuwe kaarten dicht bij het script komt en 4.5
haalt. De grens leggen we vast in 4.1, vóór het trainen.

## Stap 4A — Tussenstap: "bouw de keten vanaf nul" (DEC-33)

Start pas als het herstellen in stap 4 goed lukt. Telkens moeilijker:

- [x] 4A.1 Taak uitgeschreven: `docs/leertaken/L2-bouw-vanaf-nul.md`; Koen keurde trede 1 tot 4 goed
      (2027-01-01). Trede 5 apart
- [x] 4A.2 Script lost elke trede op (900 van 900); willekeurig haalt 0 (F94)
- [x] 4A.2a `python -m learn.nothing` traint L2, met eigen seeds. Nog niet echt gedraaid
- [x] 4A.2b Eén drill komt altijd op de plaats met het meeste erts (DEC-44). Verandert
      0,3% van de L1-antwoorden, allemaal bij `ore_gone`: eerst herlabelen, dan L2 trainen
- [x] 4A.2c Eén netwerk getraind op trede 1 tot 4: 1.188 van 1.200 (F96)
- [ ] 4A.2d Seed 1 en 2 ook, om te weten of het geen toeval is
- [ ] 4A.3 Er ontbreken twee of drie onderdelen
- [ ] 4A.4 Alleen de miner en de chest staan er nog
- [ ] 4A.5 Alleen de ore en de chest zijn er

**Klaar als:** het netwerk op nieuwe velden dicht bij het script komt, ook bij
4A.5, met 3 seeds.

## Stap 4B — Tweede leertaak: "bouw de beste opzet" (Koen, 2026-12-31)

Eerst juist bouwen (stap 4), dan optimaal: de juiste verhouding van drills,
belts, inserters en furnaces volgens hun snelheid.

**Wat "optimaal" is (Koen):** zoveel mogelijk productie per minuut, rekening
houdend met:
- **bouwkost:** alles kost materiaal, en je begint met gele belts, niet blauwe
- **plaats en organisatie:** ook belts en inserters tellen mee en nemen ruimte in
- **doorvoer:** wat een belt aankan, en hoe items best bij het volgende station
  geraken
- **bezetting:** machines draaien best continu en belts zijn goed gevuld
- **buffers:** waar nuttig, met chests of wachtrijen op de belt

Bezetting en buffers meten we, maar belonen we niet apart: de beloning is het
eindresultaat. Anders gaat de AI volle belts maken in plaats van science.

- [ ] 4B.1 Specs, recepten en bouwkost uit het spel zelf lezen, en nameten of de
      theorie klopt
- [ ] 4B.2 Rekenscript: "ik wil X per seconde, hoeveel heb ik van alles nodig?"
- [ ] 4B.2b Script met een gedeelde belt (Koen): meerdere drills langs één belt
      naar een rij furnaces, eerst 5 drills op 4 furnaces. Drills aan beide
      kanten, zodat beide lanes gevuld zijn. De lengte van de belt volgt uit het
      aantal machines. Meten: bezetting per furnace en vulling per lane
- [ ] 4B.2c Script met kruisende lijnen (Koen): daar zijn undergrounds vooral voor.
      Een paar kost altijd evenveel, dus één tegel overbruggen is duur, maar soms nodig
- [x] 4B.2d Een ore-veld volzetten (Koen): miners en belts zo dat alle ore weg raakt.
      Wat is de beste opzet, en hoeveel volle belts komen er uit het veld naar de
      chests? Eerst als script en meting, dan een voorstel voor de leertaak
      Met burner miners en zonder tweede ronde (Koen); electric miners bij stroom
- [x] 4B.2e Belt balancers (Koen), met splitters en undergrounds. Zelfde aanpak.
      Gelijk (2 naar 2, 4 naar 4) en ongelijk (3 naar 1, 1 naar 4, 2 naar 3).
      Er zijn meerdere goede oplossingen: wat telt is dat alle in- en uitgangen
      evenwichtig gebruikt worden. Geel tot 4 belts breed;
      grotere, zoals 7 naar 3, later met rood en blauw omdat die undergrounds
      verder reiken
      Beide gemeten (F74, F75)
- [x] 4B.2e2 Demo op de kijkserver: 2 ore-velden en 31 balancers met meting
      (`python -m game.showcase go 1` t.e.m. `33`); Koen kijkt nog na
- [x] 4B.2e3 Research `logistics` standaard aan in `setup.lua` (gezien door Koen), en de
      balancers in de demo ongelijke aanvoer geven (F77)
- [x] 4B.2f Balancers die ook gelijk verdelen als er een belt dicht is (DEC-36);
      lukt het niet, dan samen met Koen bekijken
- [ ] 4B.2g **Koen keurt het voorstel goed**
      `docs/leertaken/VOORSTEL-ore-veld-en-balancers.md`; de drie vragen zijn
      beantwoord (DEC-36)
- [ ] 4B.3 Taak uitschrijven, eerst voor platen — **Koen keurt goed**
- [ ] 4B.4 Script als plafond, willekeurig als vloer
- [ ] 4B.5 Netwerk: script nadoen, dan verbeteren met RL, 3 seeds

**Klaar als:** het netwerk ook met machines of aantallen die het nooit zag dicht
bij de berekende bovengrens komt.

## Stap 5 — Telkens zwaarder

Elke opdracht is een eindpunt met een hoeveelheid of snelheid (DEC-29). Elke
regel: eerst script, dan netwerk.

- [ ] 5.1 Beperkte voorraad in plaats van onbeperkt
- [ ] 5.2 Zelf coal en erts zoeken en delven, in plaats van uit het niets
      Tip van Koen: burner drills op coal die elkaar voeden, als eerste bron van
      coal (F68). Vraagt een actie om coal uit een machine te nemen. Een inserter
      die coal aanvoert moet dan als nuttig tellen (F70)
- [ ] 5.3 Zelf machines craften
- [ ] 5.4 Zelf lopen en binnen bereik bouwen
- [ ] 5.5 Stroom, als aparte leertaak: een stoomcentrale bouwen en optimaal
      uitbreiden. Vraagt een kaart met water dicht bij de fabriek
- [ ] 5.6 Red science: één lab dat continu werkt
      **Eerste grote test (Koen, 2027-01-02):** wij zetten de labs, de ore velden liggen er.
      Het model krijgt er zelf de juiste materialen in. Stroom en eerst ook coal van ons (DEC-46). Voorstel,
      **Koen keurt goed:** `docs/leertaken/VOORSTEL-red-science.md`
- [ ] 5.6b Green science erbij, in balans met wat het lab verbruikt
- [ ] 5.6c 100.000 ore zo snel mogelijk verwerken tot de meeste red science.
      **Score (Koen):** eerst de hoeveelheid, tegenover het maximum als alle ore
      naar science ging (33.333); elk gebouw en elke belt gaat daarvan af. Daarna
      telt de snelheid. Grens voor de hoeveelheid: voorstel 95%, vast te leggen
      na metingen
- [ ] 5.6d 100.000 ore voor red én green science samen: een andere verdeling en
      opbouw dan enkel red
- [ ] 5.6e Ore op: de mijn verhuizen en de belts opnieuw aansluiten of opruimen
- [ ] 5.6f Organisatie: gebieden met elk hun eigen product ("city blocks"), zodat
      niet alles door elkaar loopt
- [ ] 5.6g Treinen: ore van verder halen en de blocks verbinden
- [ ] 5.7 Blueprints als versneller, van zaken die het zelf al kan bouwen
- [ ] 5.8 Olie en vloeistoffen, blauwe science
- [ ] 5.9 Alles tot en met de raket. Eindpunt (voorbeeld van Koen): 1 raket per
      5 minuten

---

## Verbeterpunten van Koen

- [x] Inserters vielen stil door te weinig coal (2026-12-31). Alle machines
      hebben nu genoeg voor ruim 20 minuten, met een test van 20 minuten

- [x] Op kaart 6 en 7 stopte de drill omdat de ore op was (2026-12-31). Het
      script koos de arme rand van het ertsveld. Het kiest nu de rijkste plek

## Later / losse ideeën

- `learn.play.lanes`: vindt het een server die al draait, dan stopt het die bij het opruimen, ook als een andere run hem gebruikt (F87)
- Coal automatisch aanvoeren met een eigen coal-drill en belt, zodat een keten
  nooit stilvalt. Goede kandidaat voor een eerste "waarom"-taak
- Biters

## Weten voor je verder gaat

- De tien kaarten hebben geen water dicht bij het gekozen ijzererts
- **Steam heeft 2.1.28**, de testserver is 1.1.110. Die twee kunnen niet samen
- `auto_pause` moet uit, anders staat de server stil zonder spelers
- Het eerste Lua-commando op een map geeft een leeg antwoord; stuur er eerst
  één als opwarming
- Python-omgeving: `.venv-x64`. De oude `.venv` en `.venv-werk` zijn weg; de
  laptop heeft er dus geen meer
- Alles van augustus is oud materiaal: hoogstens nakijken, niet op
  verderbouwen (DEC-27)
