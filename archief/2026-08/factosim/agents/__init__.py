"""Policies.

Elke agent heeft dezelfde interface, zodat je ze in dezelfde evaluatieloop
kunt hangen:

    agent.act(obs) -> (N,) int array met acties

Meer is er niet nodig. Een leerbare policy krijgt daarnaast zijn eigen
train-interface in `factosim.train`; die hoort niet in `act()`.
"""

from .random_agent import RandomAgent
from .scripted import ScriptedAgent

__all__ = ["RandomAgent", "ScriptedAgent"]
