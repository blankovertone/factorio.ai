# Journaal

Nieuwste bovenaan. Augustus 2026: `archief/2026-08/.context/JOURNAL.md`.

## 2027-01-01 — Nacht: leertaak 1 gehaald op het grasveld

**Gedaan**
- Netwerk haalt leertaak 1 op het grasveld, 3 seeds (F80)
- Examen staal en bricks gespeeld (F81), netwerk op echte kaarten gemeten (F82)
- Echte kaarten, twee fouten tegelijk en gelijke balancers samengevoegd (F75, F78, F79)
- Rem op de GPU (gemiddeld 55%) en servers op 3 cores: pc rond 50%

**Liep mis en opgelost**
- 3 van de 310 kaarten laadden niet: olie precies op de rand
- Een meer naast het oefenveld kon een run stoppen; reset maakt die rand nu ook vrij
- Een lange test schreef pas op het einde weg; nu per potje, en hervatten kan

**Volgende stap**
- Bijtrainen gaf weinig (F83): nieuwe poging met meer kliffen, als Koen akkoord is

## 2026-12-31 — Nieuwe start

**Gedaan**
- Teruggekeken op augustus; besluit om opnieuw te beginnen (DEC-27)
- Factorio 1.1.110 server in Ubuntu, aangestuurd vanuit Python
- Koen logde in en zag live hoe een drill geplaatst werd
- Werkwijze ingevoerd, één Python-omgeving `.venv-x64`, augustus gearchiveerd
- `game/` gebouwd: servers, bouwacties, reset en drie basisketens als script
- 40 tests groen; metingen in F59 en F60

- Alle code naar het Engels; documenten blijven Nederlands (vraag van Koen)

**Liep mis en opgelost**
- De server stierf bij het opstarten omdat WSL het startscript te vroeg afsloot

- Inserters kregen 1 coal en vielen na ruim 4 minuten stil. Koen zag het; de
  tests duurden maar 1 minuut. Nu is er een test van 20 minuten

- Mijn "tien" kaarten waren er zes: naburige seeds geven dezelfde kaart (F61)
- Een server bewaarde haar wereld bij het stoppen, dus tests begonnen niet
  schoon. Nu start elke server van een kopie

**Volgende stap**
- 2.6 is gehaald: de plaatketen werkt op tien echte kaarten. Nu stap 3, meten
