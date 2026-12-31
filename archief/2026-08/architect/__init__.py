"""
architect -- de planlaag boven de simulator.

Bewust géén onderdeel van `factosim`: hier zit geen enkele neurale of
gevectoriseerde code, geen torch, geen (N, H, W)-arrays. Dit is puur
rekenen op spelgegevens -- de receptengraaf, hoeveel er per seconde moet
draaien, hoeveel machines dat zijn en hoeveel stroom dat kost.

De scheiding is ook de afhankelijkheidsrichting: `architect` mag straks
`factosim` gebruiken om een kandidaat-layout te laten doorrekenen,
`factosim` weet niets van `architect`.

Zie docs/architect/ARCHITECT.md voor het ontwerp in drie lagen.
"""

from architect import logistics, power, tree

__all__ = ["tree", "power", "logistics"]
