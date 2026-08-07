"""Haal de item-iconen van de Factorio-wiki naar `data/sprites/`.

**Waarom dit een apart script is en niet automatisch gebeurt:** de plaatjes
zijn spel-assets van Wube en auteursrechtelijk beschermd. Voor eigen gebruik
in een intern project is dat prima -- zo staat het ook in `README.md` en in
`CLAUDE.md` §Scope -- maar ze horen **niet in de git-geschiedenis**. Daarom:

- `data/sprites/` staat in `.gitignore`; de bestanden reizen via OneDrive
  mee naar de andere machine, niet via de repo
- de viewer valt terug op de lettercodes als een sprite ontbreekt, zodat
  niets stukgaat op een machine waar ze nooit gehaald zijn
- gaat de repo ooit open, dan hoeft er geen geschiedenis herschreven te
  worden

Draai:
    python scripts/fetch_sprites.py            # haalt wat er nog niet is
    python scripts/fetch_sprites.py --lijst    # toon alleen wat hij zou halen
    python scripts/fetch_sprites.py --opnieuw  # overschrijf bestaande
"""

import argparse
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOEL = ROOT / "data" / "sprites"
BASIS = "https://wiki.factorio.com/images/"

# Bestandsnaam bij ons -> paginanaam op de wiki. De namen links komen overeen
# met `factosim.explain.ENT_NAAM` en `ITEM_NAAM`, zodat de viewer ze zonder
# vertaaltabel kan vinden.
SPRITES = {
    # entiteiten
    "drill": "Electric_mining_drill.png",
    "belt": "Transport_belt.png",
    "inserter": "Inserter.png",
    "furnace": "Stone_furnace.png",
    "assembler": "Assembling_machine_1.png",
    "chest": "Wooden_chest.png",
    # items op de belt
    "erts": "Iron_ore.png",
    "plaat": "Iron_plate.png",
    "tandwiel": "Iron_gear_wheel.png",
    # ondergrond
    "erts_tegel": "Iron_ore.png",
}

UA = "factosim-dev/0.2 (intern project, eigen gebruik)"


def haal(naam, bestand, opnieuw=False):
    uit = DOEL / f"{naam}.png"
    if uit.exists() and not opnieuw:
        return "bestond al", uit.stat().st_size

    url = BASIS + bestand
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            data = r.read()
    except urllib.error.HTTPError as e:
        return f"HTTP {e.code}", 0
    except Exception as e:                      # netwerk, dns, timeout
        return f"mislukt: {e}", 0

    if not data.startswith(b"\x89PNG"):
        return "geen PNG (paginanaam klopt niet?)", 0

    uit.parent.mkdir(parents=True, exist_ok=True)
    uit.write_bytes(data)
    return "gehaald", len(data)


def main():
    p = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--lijst", action="store_true",
                   help="toon alleen wat er gehaald zou worden")
    p.add_argument("--opnieuw", action="store_true",
                   help="ook bestaande bestanden overschrijven")
    a = p.parse_args()

    print(f"bron : {BASIS}")
    print(f"doel : {DOEL.relative_to(ROOT)}  (gitignored)")
    print(f"{len(SPRITES)} bestanden\n")

    if a.lijst:
        for naam, bestand in SPRITES.items():
            staat = "aanwezig" if (DOEL / f"{naam}.png").exists() else "ontbreekt"
            print(f"  {naam:12s} <- {bestand:28s} {staat}")
        return

    totaal, mis = 0, []
    for naam, bestand in SPRITES.items():
        status, n = haal(naam, bestand, a.opnieuw)
        totaal += n if status == "gehaald" else 0
        vlag = "  " if status in ("gehaald", "bestond al") else "!!"
        print(f"{vlag} {naam:12s} {status:34s} {n / 1024:6.1f} kB")
        if vlag == "!!":
            mis.append((naam, bestand, status))

    print(f"\nnieuw opgehaald: {totaal / 1024:.1f} kB")
    if mis:
        print(f"\n{len(mis)} niet gelukt — controleer de paginanaam op de wiki:")
        for naam, bestand, status in mis:
            print(f"  {naam}: {BASIS}{bestand}  ({status})")
        print("\nDe viewer valt voor deze terug op de lettercode.")
        sys.exit(1)


if __name__ == "__main__":
    main()
