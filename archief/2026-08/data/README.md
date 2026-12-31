# Data

Ruwe data van buiten het project. Vrijwel alles hier is gitignored.

| Wat | Bestand | Status |
|---|---|---|
| `data.raw`-dump uit het echte spel | `data-raw-dump.json` | ⏳ nog niet opgehaald |
| Geëxporteerde blueprints | `blueprints/` | ⏳ fase 3 |
| Game-assets (sprites) | `base/` | ❌ niet committen — auteursrechtelijk |

**Dump maken:**

```powershell
& "C:\path\to\factorio.exe" --dump-data
# schrijft script-output\data-raw-dump.json
```

Mapping naar `factosim.sim.Config`: [`docs/FACTORIO-DATA.md`](../docs/FACTORIO-DATA.md).
