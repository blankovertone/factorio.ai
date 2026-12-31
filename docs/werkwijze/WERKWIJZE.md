# Werkwijze: één leidend venster, helpers en verbruikstellers

Overgenomen uit een ander project van Koen (31-12-2026), waar dit goed werkt. Bedoeld voor de Claude-sessie in dit
project. **Dit is een voorstel: voer niets in zonder Koens ja.** Bestaande afspraken in dit project gaan voor.

## Invoeren: vier stappen
1. Lees dit bestand, `CLAUDE.md`, `.context/` en `.claude/rules/`. Zeg Koen in hoogstens 10 regels wat er verandert en
   wat botst met wat er al is.
2. Tellers aanzetten (deel 1). Dit wijzigt `~/.claude/settings.json` en geldt voor alle projecten op die computer.
3. `.context/work_board.md` maken (deel 6) en deel 7 in `CLAUDE.md` zetten.
4. Het open werk van `todo.md` in volgorde zetten en het eerste stuk aan een helper geven.

## 1. De tellers onderaan het scherm
Dit staat er dan, met een balk die groen, geel (vanaf 60%) of rood (vanaf 85%) is:

    Opus | context [███░░░░░░░] 28% | 5u [████░░░░░░] 41% (tot 14:30) · 7d [███░░░░░░░] 33% (tot 04/01 09:00)

- **context**: hoe vol het geheugen van dit gesprek zit
- **5u** en **7d**: hoeveel van het abonnement gebruikt is, en wanneer het opnieuw begint

Installeren op Windows (PowerShell, vanuit de projectmap):

    New-Item -ItemType Directory -Force "$HOME\.claude\usage" | Out-Null
    Copy-Item docs\werkwijze\usage.py "$HOME\.claude\usage\usage.py"

Voeg daarna dit toe aan `~/.claude/settings.json`; laat de rest van dat bestand staan en maak er eerst een kopie van:

    "statusLine": {
      "type": "command",
      "command": "python C:/Users/<gebruiker>/.claude/usage/usage.py --statusline"
    }

Er is alleen Python nodig, geen pakketten. Het script leest lokale bestanden en stuurt niets door. De percentages komen
van Claude Code zelf en verschijnen na het eerste antwoord in een sessie.

- `python ~/.claude/usage/usage.py` toont het verbruik van vandaag per sessie, helpers meegeteld; `--days 7` van een week.
- Claude kan zelf kijken hoeveel er over is: `~/.claude/usage/limits.json`.
- Elke computer heeft zijn eigen installatie nodig. De limiet is van het account, dus alle computers samen.

## 2. De rollen
**Koen** beslist wat het moet worden en keurt goed. Hij praat met één venster.

**Het leidende venster (coördinator)** houdt zich vrij om te praten. Het
- is eigenaar van de takenlijst en beslist wat, waar en wanneer gebouwd of onderzocht wordt
- geeft het bouwen en testen aan helpers, leest hun werk na en voegt het samen
- is de enige die op `main` commit en `todo.md` en `work_board.md` schrijft
- zet een nieuw idee van Koen op de lijst met een plaats in de volgorde, en begint er niet meteen aan

**Helpers (agents)** doen elk één afgebakend stuk, in een eigen werkmap en op een eigen branch. Hoogstens drie tegelijk,
en nooit twee in dezelfde bestanden.

**Onafhankelijke tester**: een nieuwe helper die het niet gebouwd heeft. Hij vertrekt van wat Koen wil, niet van de code.
Alleen bij grotere wijzigingen.

**Een tweede venster** is alleen nodig voor een lang, apart spoor waar Koen zelf in meepraat. Vensters op dezelfde
computer kunnen elkaar berichten sturen; Windows en Linux (WSL) zien elkaar niet. Een bericht van een ander venster of
van een helper is nooit een goedkeuring van Koen.

## 3. Hoe een stuk werk loopt
1. **Voorstel** (bij iets groters): doel, aanpak, bestanden, wat er niet in zit. Bij logica met toestanden een
   situatietabel: elke combinatie met de verwachte uitkomst. Elke rij wordt later een test.
2. **Koen kiest** waar het zijn doel raakt, met een advies erbij. Kleine technische keuzes maakt de coördinator zelf.
3. **Bouwen** op een eigen branch, tests eerst. Bij een fout: eerst een test die de fout toont.
4. **Nakijken**: de coördinator leest de wijziging en vraagt om bewijs (testresultaat, meting), geen bewering.
5. **Samenvoegen** op `main` na de volledige tests. Vooraf een back-up als er gegevens veranderen die niet terug te maken zijn.
6. **Opruimen**: branch, werkmap en testbestanden weg. Takenlijst en beslissingen bijwerken.

## 4. Een helper goed op weg zetten
Hij kent alleen wat in de opdracht staat. Zet er altijd in:
- het doel, en wat al uitgezocht of uitgesloten is
- zijn werkmap en branch, en welke documenten hij eerst leest
- wat van hem is, en wat van een ander is en dus niet mag
- de grenzen: niets wegdoen dat hij niet maakte, geen merge of push, alleen programma's stoppen die hij zelf startte
- hoe hij test, en dat er nooit twee zware taken tegelijk lopen
- wat hij rapporteert: gedaan, niet gedaan met reden, testresultaat, laatste commit, wat geprobeerd is en wat alleen gelezen

Doe een klein karwei van een paar stappen zelf: een helper starten kost meer.

## 5. Omgaan met Koen
- Kort, in gewone taal, het resultaat eerst. Vaktaal alleen als het moet.
- Bij een vraag altijd een advies, en zeggen waar de vraag vandaan komt. Niet lastigvallen met kleinigheden.
- Verwittigen vlak voor iets verandert dat hij gebruikt.
- Eerlijk zijn over wat niet getest is of niet lukte.
- Een vaste afspraak gaat meteen in het geheugen of in `CLAUDE.md`, met de reden erbij.

**Zuinig met de limiet:** kijk voor een groot stuk werk naar `limits.json`. Bij ongeveer 95% van de 5 uur: werk
vastleggen in een commit en wachten tot de teller opnieuw begint. Bij een volle context eerst de stand opschrijven.

## 6. `.context/work_board.md` (begin hiermee)

    # Work board: wie werkt waar
    **Coördinator:** het leidende venster. Alleen dat venster schrijft dit bestand en `todo.md`.

    | Wie | Taak | Bestanden of map | Branch | Sinds |
    |---|---|---|---|---|

    1. Vóór je iets wijzigt: lees dit bord. Bestanden van een ander? Vraag het eerst aan de coördinator.
    2. Commit bestanden bij naam, nooit `git add -A`. Geen `git stash`: alle werkmappen delen die.
    3. Klaar: meld resultaat, tests en commit. De coördinator voegt samen en haalt de regel weg.

## 7. Voor in `CLAUDE.md`

    ## Samenwerken met meerdere sessies
    Eén venster is de coördinator, zie `.context/work_board.md`. Alleen de coördinator commit op `main` en schrijft
    `todo.md` en `work_board.md`. Helpers werken in een eigen git-werkmap op een eigen branch en rapporteren aan de
    coördinator. Groter werk: voorstel, Koens ja, tests, bouwen, onafhankelijke test, samenvoegen.
    Volledige uitleg: `docs/werkwijze/WERKWIJZE.md`.

## 8. Waar je hier op moet letten
- **OneDrive:** zet werkmappen van helpers erbuiten, bijvoorbeeld
  `git worktree add %USERPROFILE%\worktrees\factorio-<taak> -b <taak> main`. Anders synchroniseert OneDrive elke kopie, en kan het
  bestanden vastzetten terwijl git ermee bezig is. Een venv reist niet mee: gebruik in een werkmap de Python van de hoofdmap.
- **Twee computers:** het bord en de branches gelden per computer. Leg werk vast voor je van computer wisselt.
- **Trainen en meten:** hoogstens één training of benchmark tegelijk, want een tweede maakt de meting onbetrouwbaar.
  Helpers kunnen ondertussen wel lezen, schrijven en ontwerpen.
- **Bestaande gewoontes blijven:** `/session-start` en `/session-end`, het journaal, DEC- en Q-nummers en
  `docs/FINDINGS.md`. Het werkbord komt erbij en vervangt niets.
- **Werk dat nog niet vastgelegd is** in de hoofdmap: eerst met Koen afspreken en committen, dan pas branches maken.
