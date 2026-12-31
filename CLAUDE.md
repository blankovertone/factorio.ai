# Factorio.AI

**Eigenaar:** Koen Van Bortel · **Nieuwe start:** 2026-12-31 (DEC-27)

## Doel

Een neuraal netwerk dat **Factorio 1.1 zelfstandig speelt**, zonder mens, tot
de raket. Het bouwt zelf en weet waarom iets nodig is. Blueprints zijn een
versneller, geen vervanging.

## Aanpak

1. **Het echte spel eerst.** Python stuurt een Factorio-server aan
2. **Dan een script** dat de taak oplost. Zo weten we dat de acties volstaan,
   en hebben we een meetlat en voorbeelden
3. **Dan het netwerk**, dat eerst het script nadoet en daarna zelf verbetert
4. **Telkens zwaarder:** rechtstreeks plaatsen → beperkte voorraad → craften →
   lopen → stroom → science → raket

Spelmodus: normale freeplay, zonder biters.

## Bij de start van een sessie

Lees `.context/todo.md`, `.context/work_board.md` en de bovenste entry van
`.context/JOURNAL.md`. Of draai `/session-start`.

## Mappen

| Map | Wat |
|---|---|
| `game/` | Verbinding met Factorio: server, commando's, bouwacties |
| `tasks/` | Leertaken: oefening, script dat ze oplost, meten en tonen |
| `learn/` | Het netwerk: wat het ziet, trainen, spelen en beoordelen |
| `tests/` | Tests; die in `tests/ingame/` en `tests/tasks/` starten een eigen testserver |
| `docs/` | Uitleg, metingen, werkwijze |
| `.context/` | Todo, werkbord, journaal, beslissingen |
| `archief/2026-08/` | Oud concept. Hoogstens referentie, niets uit importeren |

De server zelf staat in Ubuntu (WSL): `~/factorio-1.1`, met de werelden in
`~/factorio-ai`. Hoe dat werkt: `docs/SPELVERBINDING.md`.

## Waar staat wat

| Soort informatie | Bron |
|---|---|
| Wat er te doen is | `.context/todo.md` |
| Beslissingen (DEC-xx) en open vragen (Q-xx) | `.context/decisions.md` |
| Metingen (F59 en verder) | `docs/FINDINGS.md` |
| De verbinding met het spel | `docs/SPELVERBINDING.md` |
| Computers, Python-omgeving, OneDrive | `docs/WORKFLOW.md` |

Zet elk feit op één plaats en verwijs ernaar.

## Samenwerken met meerdere sessies

Eén venster is de coördinator, zie `.context/work_board.md`. Alleen de
coördinator commit op `main` en schrijft `todo.md` en `work_board.md`. Helpers
werken in een eigen git-werkmap op een eigen branch en rapporteren aan de
coördinator. Groter werk: voorstel, Koens ja, tests, bouwen, onafhankelijke
test, samenvoegen. Volledige uitleg: `docs/werkwijze/WERKWIJZE.md`.
