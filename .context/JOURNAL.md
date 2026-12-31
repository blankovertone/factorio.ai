# Journaal

Nieuwste bovenaan. Augustus 2026: `archief/2026-08/.context/JOURNAL.md`.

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
