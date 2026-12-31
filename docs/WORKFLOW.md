# Computers en omgeving

| Machine | Rol |
|---|---|
| Vaste pc (`pc5080`, RTX 5080) | alles: server, training, git push |
| Laptop (ARM) | lezen en schrijven; heeft geen Python-omgeving meer |

**Python:** `.venv-x64` in de projectmap, Python 3.12. Opnieuw maken:

```powershell
& "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe" -m venv .venv-x64
.\.venv-x64\Scripts\python.exe -m pip install -r requirements.txt
.\.venv-x64\Scripts\python.exe -m pip install torch --index-url https://download.pytorch.org/whl/cu130
```

De RTX 5080 werkt niet met torch voor `cu124`.

**OneDrive:** sluit `.venv-x64` uit van de sync. Werk nooit tegelijk op twee
computers in deze map, want OneDrive kan `.git` beschadigen. Wacht op het
groene vinkje voor je van computer wisselt.

**Git:** de remote is een privé GitHub-repo; pushen kan alleen vanaf de vaste
pc. Checkpoints (`*.pt`) en spelbestanden komen niet in git.
