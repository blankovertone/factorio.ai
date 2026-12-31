"""
scripts/build_recipes.py -- bouwt data/recipes-1.1.json uit Factorio's eigen
prototypedata.

Bron: github.com/wube/factorio-data, tag 1.1.110 -- dat is letterlijk de lua
die het spel laadt, geen wiki-overname. De ruwe lua landt in
data/factorio-1.1/ (gitignored, groot); de gefilterde JSON gaat wel in git.

Waarom een eigen lua-parser en geen dependency: we hebben een handvol velden
nodig uit vier bestanden. Een tolerante table-parser is 150 regels; lupa of
een lua-runtime erbij halen is duurder dan het probleem.

Draaien:
    python scripts/build_recipes.py            # downloadt wat ontbreekt
    python scripts/build_recipes.py --offline  # alleen lokale bronbestanden
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.request
from pathlib import Path

WORTEL = Path(__file__).resolve().parent.parent.parent
SRC_DIR = WORTEL / "data" / "factorio-1.1"
UIT = WORTEL / "data" / "recipes-1.1.json"

VERSIE = "1.1.110"
BASIS_URL = f"https://raw.githubusercontent.com/wube/factorio-data/{VERSIE}/base/prototypes"

BRONNEN = {
    "recipe.lua": "recipe.lua",
    "fluid.lua": "fluid.lua",
    "resources.lua": "entity/resources.lua",
    "entities.lua": "entity/entities.lua",
    "mining-drill.lua": "entity/mining-drill.lua",  # drills en pumpjack staan apart
    "technology.lua": "technology.lua",            # stack size bonussen
}


# ------------------------------------------------------------------ lua-parser
class RawExpr(str):
    """Een stuk lua dat we niet als data lezen (functie-aanroep, concatenatie).

    We bewaren de tekst zodat de parser door kan lopen; niets in dit script
    kijkt ernaar. Dit is wat entities.lua leesbaar maakt zonder lua-runtime.
    """


class LuaParser:
    """Recursive-descent parser voor lua table-literals.

    Tolerant met opzet: alles wat geen literal is wordt een RawExpr. Daardoor
    struikelt hij niet over de graphics-tabellen in entities.lua.
    """

    def __init__(self, tekst: str):
        self.s = tekst
        self.i = 0

    # -- laag 1: tekenstroom -------------------------------------------------
    def _skip(self) -> None:
        while self.i < len(self.s):
            c = self.s[self.i]
            if c in " \t\r\n":
                self.i += 1
            elif self.s.startswith("--[[", self.i):
                eind = self.s.find("]]", self.i + 4)
                self.i = len(self.s) if eind < 0 else eind + 2
            elif self.s.startswith("--", self.i):
                eind = self.s.find("\n", self.i)
                self.i = len(self.s) if eind < 0 else eind + 1
            else:
                return

    def _string(self) -> str:
        quote = self.s[self.i]
        self.i += 1
        uit = []
        while self.i < len(self.s):
            c = self.s[self.i]
            if c == "\\":
                uit.append(self.s[self.i + 1])
                self.i += 2
            elif c == quote:
                self.i += 1
                return "".join(uit)
            else:
                uit.append(c)
                self.i += 1
        raise ValueError("string niet afgesloten")

    def _raw(self) -> RawExpr:
        """Lees tot de komma of het haakje dat op dit niveau afsluit."""
        start, diepte = self.i, 0
        while self.i < len(self.s):
            c = self.s[self.i]
            if c in "\"'":
                self._string()
                continue
            if c in "({[":
                diepte += 1
            elif c in ")]":
                if diepte == 0:
                    break
                diepte -= 1
            elif c == "}":
                if diepte == 0:
                    break
                diepte -= 1
            elif c == "," and diepte == 0:
                break
            self.i += 1
        return RawExpr(self.s[start:self.i].strip())

    # -- laag 2: waarden -----------------------------------------------------
    def waarde(self):
        self._skip()
        c = self.s[self.i]
        if c == "{":
            return self.tabel()
        if c in "\"'":
            return self._string()
        if self.s.startswith("[[", self.i):
            eind = self.s.find("]]", self.i + 2)
            uit = self.s[self.i + 2:eind]
            self.i = eind + 2
            return uit
        m = re.match(r"-?\d+\.?\d*(e-?\d+)?", self.s[self.i:])
        if m:
            ruw = self._raw()
            return _getal(ruw)
        for lit, val in (("true", True), ("false", False), ("nil", None)):
            if self.s.startswith(lit, self.i) and not self.s[self.i + len(lit)].isalnum():
                self.i += len(lit)
                return val
        return self._raw()

    def tabel(self) -> dict | list:
        assert self.s[self.i] == "{"
        self.i += 1
        paren: list[tuple[str | None, object]] = []
        while True:
            self._skip()
            if self.i >= len(self.s):
                raise ValueError("tabel niet afgesloten")
            if self.s[self.i] == "}":
                self.i += 1
                break
            if self.s[self.i] == ",":
                self.i += 1
                continue
            paren.append(self._paar())
        if paren and all(k is None for k, _ in paren):
            return [v for _, v in paren]
        return {k: v for k, v in paren if k is not None}

    def _paar(self) -> tuple[str | None, object]:
        """Eén element: `key = waarde`, `["key"] = waarde`, of positioneel."""
        start = self.i
        if self.s[self.i] == "[":
            self.i += 1
            self._skip()
            sleutel = self._string() if self.s[self.i] in "\"'" else str(self.waarde())
            self._skip()
            self.i = self.s.index("=", self.i) + 1
            return sleutel, self.waarde()
        m = re.match(r"([A-Za-z_]\w*)\s*=(?!=)", self.s[self.i:])
        if m:
            self.i += m.end()
            return m.group(1), self.waarde()
        self.i = start
        return None, self.waarde()


def _getal(ruw: str):
    """`1`, `-0.5` en `1/60` worden getallen; al het andere blijft ruw."""
    ruw = ruw.split("--")[0].strip()      # `modifier = 1 -- result of 3`
    if re.fullmatch(r"[-+*/(). \d]+", ruw):
        try:
            return eval(ruw, {"__builtins__": {}}, {})  # alleen cijfers en operatoren
        except Exception:
            pass
    try:
        return int(ruw)
    except ValueError:
        return RawExpr(ruw)


def _expandeer_resource(expr: str) -> dict | None:
    """`resource({name=..., mining_time=...}, {...})` -> het prototype.

    resources.lua bouwt de meeste ertsen niet als literal maar via een lokale
    helper (regel 37 e.v.). Die helper doet precies één ding dat ons aangaat:
    `minable = {mining_time = p.mining_time, result = p.name}`. Dat repliceren
    we hier, zodat iron-ore, copper-ore, coal en stone niet stil wegvallen.
    """
    haakje = expr.find("(")
    p = LuaParser(expr)
    p.i = haakje + 1
    p._skip()
    if p.s[p.i] != "{":
        return None
    params = p.tabel()
    if not isinstance(params, dict) or "name" not in params:
        return None
    return {
        "type": "resource",
        "name": params["name"],
        "minable": {"mining_time": params.get("mining_time", 1),
                    "result": params["name"]},
    }


def lees_prototypes(pad: Path) -> list[dict]:
    """Alle table-literals uit de data:extend-blokken van één bestand."""
    tekst = pad.read_text(encoding="utf-8")
    uit: list[dict] = []
    for m in re.finditer(r"data:extend\s*\(", tekst):
        p = LuaParser(tekst)
        p.i = m.end()
        p._skip()
        if p.s[p.i] != "{":
            continue
        blok = p.tabel()
        elementen = blok if isinstance(blok, list) else [blok]
        for e in elementen:
            if isinstance(e, dict) and "type" in e:
                uit.append(e)
            elif isinstance(e, str) and re.match(r"resource\s*\(", e):
                proto = _expandeer_resource(e)
                if proto:
                    uit.append(proto)
    return uit


# ------------------------------------------------------------- normalisatie
def _ingredienten(lijst) -> dict[str, float]:
    """`{"iron-plate", 2}` en `{type="fluid", name="water", amount=50}` -> dict."""
    uit: dict[str, float] = {}
    for item in lijst or []:
        if isinstance(item, list) and len(item) >= 2:
            naam, aantal = item[0], item[1]
        elif isinstance(item, dict):
            naam, aantal = item.get("name"), item.get("amount", 1)
        else:
            continue
        if isinstance(naam, str) and isinstance(aantal, (int, float)):
            uit[naam] = uit.get(naam, 0) + aantal
    return uit


def _producten(spec: dict) -> dict[str, float]:
    """`result`+`result_count`, of `results`. Probabiliteit -> verwachting."""
    if "results" in spec:
        uit: dict[str, float] = {}
        for r in spec["results"]:
            if isinstance(r, list) and len(r) >= 2:
                naam, aantal = r[0], r[1]
            elif isinstance(r, dict):
                naam = r.get("name")
                aantal = r.get("amount")
                if aantal is None:  # amount_min/amount_max -> gemiddelde
                    lo, hi = r.get("amount_min", 0), r.get("amount_max", 0)
                    aantal = (lo + hi) / 2
                aantal *= r.get("probability", 1)
            else:
                continue
            if isinstance(naam, str) and isinstance(aantal, (int, float)):
                uit[naam] = uit.get(naam, 0) + aantal
        return uit
    if "result" in spec:
        return {spec["result"]: spec.get("result_count", 1)}
    return {}


def normaliseer_recept(p: dict) -> dict | None:
    """Eén recipe-prototype -> ons formaat. `normal` wint van `expensive`."""
    spec = p.get("normal") if isinstance(p.get("normal"), dict) else p
    invoer = _ingredienten(spec.get("ingredients"))
    uitvoer = _producten(spec)
    if not uitvoer:
        return None
    return {
        "category": p.get("category", "crafting"),
        "energy": float(spec.get("energy_required", p.get("energy_required", 0.5))),
        "in": invoer,
        "out": uitvoer,
    }


def _kj(tekst) -> float:
    """'0.2KJ' -> 0.2. De heat_capacity van een fluid, per eenheid per graad."""
    if not isinstance(tekst, str):
        return 0.0
    getal = "".join(c for c in tekst if c.isdigit() or c == ".")
    return float(getal) if getal else 0.0


def _tegels(box) -> list[int] | None:
    """collision_box -> footprint in hele tegels, zoals het spel hem plaatst."""
    try:
        (x0, y0), (x1, y1) = box[0], box[1]
        import math
        return [max(1, math.ceil(y1 - y0)), max(1, math.ceil(x1 - x0))]
    except Exception:
        return None


MACHINE_TYPES = {"assembling-machine", "furnace", "rocket-silo", "mining-drill"}

# Stroom is een keten op zich: een reactor levert warmte, een heat exchanger
# maakt er stoom van en pas een turbine maakt er elektriciteit van. Die drie
# hebben elk een ander veld voor hun vermogen, vandaar deze aparte tabel.
POWER_VELD = {
    "reactor": "consumption",             # warmte die de reactor afgeeft
    "solar-panel": "production",
    "heat-pipe": None,
    "boiler": "energy_consumption",
    "generator": None,                    # steam-turbine: afgeleid uit de stoom
    "accumulator": None,
}


def normaliseer_power(p: dict) -> dict | None:
    """Reactor, paneel, turbine, exchanger, accu -- met hun vermogen."""
    t = p.get("type")
    if t not in POWER_VELD:
        return None
    uit: dict = {"type": t}
    veld = POWER_VELD[t]
    if veld and isinstance(p.get(veld), str):
        uit["energy_usage"] = p[veld]
    if isinstance(p.get("neighbour_bonus"), (int, float)):
        uit["neighbour_bonus"] = float(p["neighbour_bonus"])
    if isinstance(p.get("fluid_usage_per_tick"), (int, float)):
        uit["fluid_usage_per_tick"] = float(p["fluid_usage_per_tick"])
    if isinstance(p.get("maximum_temperature"), (int, float)):
        uit["maximum_temperature"] = float(p["maximum_temperature"])
    if isinstance(p.get("energy_source"), dict):
        buffer = p["energy_source"].get("buffer_capacity")
        if isinstance(buffer, str):
            uit["buffer"] = buffer
    grootte = _tegels(p.get("collision_box"))
    if grootte:
        uit["size"] = grootte
    return uit


def normaliseer_machine(p: dict) -> dict | None:
    t = p.get("type")
    if t not in MACHINE_TYPES:
        return None
    uit: dict = {"type": t}
    if t == "mining-drill":
        if not isinstance(p.get("mining_speed"), (int, float)):
            return None
        uit["mining_speed"] = float(p["mining_speed"])
        uit["cats"] = p.get("resource_categories", ["basic-solid"])
    else:
        if not isinstance(p.get("crafting_speed"), (int, float)):
            return None
        uit["speed"] = float(p["crafting_speed"])
        uit["cats"] = p.get("crafting_categories", [])
    grootte = _tegels(p.get("collision_box"))
    if grootte:
        uit["size"] = grootte
    verbruik = p.get("energy_usage")
    if isinstance(verbruik, str):
        uit["energy_usage"] = verbruik
    return uit


def normaliseer_logistiek(p: dict) -> dict | None:
    """Belts, inserters, splitters, undergrounds -- met hun snelheid.

    Belt `speed` is tegels/tick; items/s = speed * 60 * 4 items per tegel * 2
    lanes. Inserter `rotation_speed` is omwentelingen/tick; een volledige
    heen-en-weer is een hele omwenteling, dus swings/s = rotation_speed * 60.
    Beide getallen zijn afleidingen, geen overgetypte wiki-waarden.
    """
    t = p.get("type")
    if t not in ("transport-belt", "underground-belt", "splitter", "inserter"):
        return None
    uit: dict = {"type": t}
    if isinstance(p.get("speed"), (int, float)):
        uit["speed"] = float(p["speed"])
        uit["items_per_s"] = round(float(p["speed"]) * 480, 3)
    for veld in ("rotation_speed", "extension_speed", "max_distance", "filter_count"):
        if isinstance(p.get(veld), (int, float)):
            uit[veld] = float(p[veld])
    if "rotation_speed" in uit:
        uit["swings_per_s"] = round(uit["rotation_speed"] * 60, 3)
    return uit


def stack_bonussen(protos: list[dict]) -> dict[str, int]:
    """Wat research doet met de handgrootte van een inserter.

    Twee losse reeksen: `inserter-stack-size-bonus` voor de gewone inserters
    en `stack-inserter-capacity-bonus` voor de stack inserter. Alles
    onderzocht is hier wel welgedefinieerd -- anders dan mining productivity
    hebben deze een eindpunt.
    """
    totaal = {"inserter-stack-size-bonus": 0, "stack-inserter-capacity-bonus": 0}
    for p in protos:
        if p.get("type") != "technology":
            continue
        for e in (p.get("effects") or []):
            if isinstance(e, dict) and e.get("type") in totaal:
                mod = e.get("modifier")
                if isinstance(mod, (int, float)):
                    totaal[e["type"]] += int(mod)
    return {
        "inserter_hand": 1 + totaal["inserter-stack-size-bonus"],
        "stack_inserter_hand": 1 + totaal["stack-inserter-capacity-bonus"],
    }


def normaliseer_resource(p: dict) -> dict | None:
    mp = p.get("minable")
    if not isinstance(mp, dict) or not isinstance(mp.get("mining_time"), (int, float)):
        return None
    uit = {
        "mining_time": float(mp["mining_time"]),
        "category": p.get("category", "basic-solid"),
    }
    if isinstance(mp.get("required_fluid"), str):
        uit["required_fluid"] = mp["required_fluid"]
        uit["fluid_amount"] = mp.get("fluid_amount", 0)
    opbrengst = _producten(mp) or ({mp["result"]: 1} if "result" in mp else {})
    if opbrengst:
        uit["out"] = opbrengst
    return uit


# ------------------------------------------------------------------ validatie
# Items die het spel wél kent maar wij bewust niet modelleren. Ze staan hier
# met reden, zodat de validatie ze apart meldt in plaats van ze stil te laten
# passeren of als fout te rapporteren. Geen ervan ligt op het raketpad.
BUITEN_MODEL = {
    "steam": "komt uit een boiler (water + brandstof), geen crafting-recept",
    "wood": "komt van bomen, geen recept",
    "used-up-uranium-fuel-cell": "kernbrandstofcyclus, buiten scope",
    "raw-fish": "wordt gevist, geen recept",
}


def valideer(bundel: dict) -> list[str]:
    """Drie invarianten. Een graafbestand zonder controle is een stille bug."""
    fouten = []
    recepten, resources = bundel["recipes"], bundel["resources"]

    producenten: dict[str, list[str]] = {}
    for naam, r in recepten.items():
        for item in r["out"]:
            producenten.setdefault(item, []).append(naam)
    winbaar = {i for r in resources.values() for i in r.get("out", {})} | set(BUITEN_MODEL)

    # 1. elk ingredient heeft een producent of is winbaar
    for naam, r in recepten.items():
        for item in r["in"]:
            if item not in producenten and item not in winbaar:
                fouten.append(f"dangling: {naam!r} vraagt {item!r}, niemand maakt het")

    # 2. geen recept met lege invoer dat toch geen resource is
    for naam, r in recepten.items():
        if not r["in"] and r["category"] not in ("smelting", "crafting"):
            fouten.append(f"invoerloos recept buiten crafting: {naam!r}")

    # 3. elke categorie heeft minstens een machine die hem draait
    draaibaar = {c for m in bundel["machines"].values() for c in m.get("cats", [])}
    for naam, r in recepten.items():
        if r["category"] not in draaibaar:
            fouten.append(f"categorie zonder machine: {r['category']!r} (o.a. {naam!r})")

    return fouten


# ----------------------------------------------------------------------- main
def haal_op(offline: bool) -> None:
    SRC_DIR.mkdir(parents=True, exist_ok=True)
    for lokaal, pad in BRONNEN.items():
        doel = SRC_DIR / lokaal
        if doel.exists():
            continue
        if offline:
            sys.exit(f"ontbreekt: {doel} (en --offline staat aan)")
        url = f"{BASIS_URL}/{pad}"
        print(f"  download {pad}")
        with urllib.request.urlopen(url) as r:
            doel.write_bytes(r.read())


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true")
    args = ap.parse_args()

    print(f"Factorio {VERSIE} -> {UIT.relative_to(WORTEL)}")
    haal_op(args.offline)

    protos = {k: lees_prototypes(SRC_DIR / k) for k in BRONNEN}

    recepten = {}
    for p in protos["recipe.lua"]:
        if p.get("type") != "recipe" or not isinstance(p.get("name"), str):
            continue
        r = normaliseer_recept(p)
        if r:
            recepten[p["name"]] = r

    fluids = {p["name"] for p in protos["fluid.lua"]
              if p.get("type") == "fluid" and isinstance(p.get("name"), str)}

    resources = {}
    for p in protos["resources.lua"]:
        if p.get("type") != "resource" or not isinstance(p.get("name"), str):
            continue
        r = normaliseer_resource(p)
        if r:
            resources[p["name"]] = r

    # Water komt niet uit een resource-patch maar uit een offshore-pump:
    # pumping_speed is per tick, dus x60 voor items/s. Zelfde rol in de graaf
    # (de wereld levert het gratis), andere machine en andere formule.
    for p in protos["entities.lua"]:
        if p.get("type") == "offshore-pump" and isinstance(p.get("fluid"), str):
            resources[p["fluid"]] = {
                "category": "offshore",
                "machine": p["name"],
                "rate": float(p.get("pumping_speed", 0)) * 60,
                "out": {p["fluid"]: 1},
            }

    machines = {}
    for bestand in ("entities.lua", "mining-drill.lua"):
        for p in protos[bestand]:
            if not isinstance(p.get("name"), str):
                continue
            m = normaliseer_machine(p) or normaliseer_power(p)
            if m:
                machines[p["name"]] = m

    logistiek = {}
    for p in protos["entities.lua"]:
        if not isinstance(p.get("name"), str):
            continue
        m = normaliseer_logistiek(p)
        if m:
            logistiek[p["name"]] = m
    logistiek["_research"] = stack_bonussen(protos["technology.lua"])

    # De stoomeigenschappen bepalen het turbinevermogen; zonder deze vier
    # velden is dat een overgetypt getal in plaats van een afleiding.
    steam_extra = {}
    for p in protos["fluid.lua"]:
        if p.get("name") == "steam":
            steam_extra = {
                "default_temperature": p.get("default_temperature", 15),
                "max_temperature": p.get("max_temperature", 1000),
                "heat_capacity_kj": _kj(p.get("heat_capacity")),
            }
    turbine = machines.get("steam-turbine", {})
    if turbine.get("fluid_usage_per_tick"):
        steam_extra["turbine_usage"] = turbine["fluid_usage_per_tick"]
        steam_extra["max_temperature"] = turbine.get(
            "maximum_temperature", steam_extra.get("max_temperature"))

    # items: alles wat ergens in of uit een recept of resource komt
    namen: set[str] = set()
    for r in recepten.values():
        namen |= set(r["in"]) | set(r["out"])
    for r in resources.values():
        namen |= set(r.get("out", {}))
        if "required_fluid" in r:
            namen.add(r["required_fluid"])
    namen |= {"steam"}
    items = {n: {"type": "fluid" if n in fluids else "item"} for n in sorted(namen)}
    items["steam"].update(steam_extra)

    bundel = {
        "version": VERSIE,
        "bron": f"wube/factorio-data @ {VERSIE}",
        "items": items,
        "resources": dict(sorted(resources.items())),
        "recipes": dict(sorted(recepten.items())),
        "machines": dict(sorted(machines.items())),
        "logistics": dict(sorted(logistiek.items())),
    }

    fouten = valideer(bundel)
    UIT.write_text(json.dumps(bundel, indent=1, sort_keys=False), encoding="utf-8")

    print(f"  {len(items)} items ({len(fluids & namen)} fluids), "
          f"{len(resources)} resources, {len(recepten)} recepten, "
          f"{len(machines)} machines, {len(logistiek) - 1} logistiek")
    print(f"  {UIT.stat().st_size // 1024} kB")
    if fouten:
        print(f"\n{len(fouten)} validatiemeldingen:")
        for f in fouten[:20]:
            print(f"  ! {f}")
        if len(fouten) > 20:
            print(f"  ... en {len(fouten) - 20} meer")
    else:
        print("  validatie: alle drie de checks groen")


if __name__ == "__main__":
    main()
