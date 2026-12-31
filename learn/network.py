"""The network: a map in, a map out.

Every layer keeps the 32 x 32 tiles, so an answer stays on the tile it is about.
The layers look further and further apart (dilation 1, 2, 4, 8, twice): together
38 tiles in each direction, so every tile can take the whole field into account.
A repair depends on both ends of the chain, so this reach is needed.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import NamedTuple

import numpy as np
import torch
from torch import Tensor, nn
from torch.nn import functional as F

from learn.actions import DONE, ENDS, KINDS, NONE, TILES, Label, to_action
from learn.encoding import CHANNELS, DIRECTIONS, GLOBALS, Encoded, encode
from tasks.episode import BUILDINGS, MAX_ACTIONS, Action
from tasks.faults import SIZE

# What every input and output means. It is saved with a model, which is useless
# once any of this has changed.
NAMES = {"channels": list(CHANNELS), "globals": list(GLOBALS), "kinds": list(KINDS), "buildings": list(BUILDINGS),
         "max_actions": MAX_ACTIONS}  # actions_left is a part of it


@dataclass(frozen=True)
class Shape:
    width: int = 96
    dilations: tuple[int, ...] = (1, 2, 4, 8, 1, 2, 4, 8)


class Answer(NamedTuple):
    where: Tensor  # batch x (DONE + 1)
    building: Tensor  # batch x choices x tiles, and the same for the next two
    direction: Tensor
    end: Tensor


class Block(nn.Module):
    def __init__(self, width: int, dilation: int):
        super().__init__()
        self.far = nn.Conv2d(width, width, 3, padding=dilation, dilation=dilation, bias=False)
        self.near = nn.Conv2d(width, width, 3, padding=1, bias=False)
        self.norm1, self.norm2 = nn.BatchNorm2d(width), nn.BatchNorm2d(width)

    def forward(self, x: Tensor) -> Tensor:
        return F.relu(x + self.norm2(self.near(F.relu(self.norm1(self.far(x))))))


class Network(nn.Module):
    def __init__(self, shape: Shape = Shape()):
        super().__init__()
        self.shape = shape
        w = shape.width
        self.start = nn.Conv2d(len(CHANNELS) + len(GLOBALS) + 1, w, 3, padding=1)
        self.blocks = nn.Sequential(*(Block(w, d) for d in shape.dilations))
        self.per_tile = nn.Sequential(nn.Conv2d(w, w, 1), nn.ReLU(),
                                      nn.Conv2d(w, len(KINDS) + len(BUILDINGS) + len(DIRECTIONS) + len(ENDS), 1))
        # "Done" means nothing is wrong anywhere: the maximum shows whether any
        # tile objects.
        self.done = nn.Sequential(nn.Linear(2 * w, w), nn.ReLU(), nn.Linear(w, 1))

    def forward(self, field: Tensor, globals_: Tensor) -> Answer:
        n = len(field)
        everywhere = globals_[:, :, None, None].expand(-1, -1, SIZE, SIZE)
        # The ones end at the edge of the field, so the network can see the edge.
        ones = field.new_ones(n, 1, SIZE, SIZE)
        x = self.blocks(F.relu(self.start(torch.cat([field, everywhere, ones], 1))))
        kinds, building, direction, end = self.per_tile(x).flatten(2).split(
            [len(KINDS), len(BUILDINGS), len(DIRECTIONS), len(ENDS)], 1)
        done = self.done(torch.cat([x.mean((2, 3)), x.amax((2, 3))], 1))
        return Answer(torch.cat([kinds.flatten(1), done], 1), building, direction, end)


def to_fields(index: Tensor, value: Tensor, sample: Tensor, n: int) -> Tensor:
    """The sparse numbers of n observations as one full tensor."""
    size = len(CHANNELS) * TILES
    field = torch.zeros(n * size, device=value.device)
    field[sample * size + index] = value
    return field.view(n, len(CHANNELS), SIZE, SIZE)


def loss(answer: Answer, label: Tensor) -> Tensor:
    """`label`: batch x 4, a Label per row. Building, direction and end only
    count at the tile of the script, and only where that choice exists."""
    total = F.cross_entropy(answer.where.float(), label[:, 0])
    rows = torch.arange(len(label), device=label.device)
    tile = label[:, 0] % TILES
    for choices, wanted in ((answer.building, label[:, 1]), (answer.direction, label[:, 2]), (answer.end, label[:, 3])):
        part = F.cross_entropy(choices[rows, :, tile].float(), wanted, ignore_index=NONE, reduction="sum")
        total = total + part / len(label)
    return total


def choose(answer: Answer) -> Tensor:
    """The most likely answer: batch x 4, like the labels."""
    where = answer.where.argmax(1)
    rows = torch.arange(len(where), device=where.device)
    tile = where % TILES
    building, direction, end = (c[rows, :, tile].argmax(1) for c in (answer.building, answer.direction, answer.end))
    place = where < TILES
    under = place & (building == BUILDINGS.index("underground-belt"))
    return torch.stack([where, building.where(place, NONE), direction.where(place, NONE), end.where(under, NONE)], 1)


def save(net: Network, path: Path, **about) -> None:
    torch.save({"weights": net.state_dict(), "shape": asdict(net.shape), "names": NAMES, "about": about}, path)


def load(path: Path, device: str = "cuda") -> Network:
    saved = torch.load(path, map_location=device, weights_only=True)
    if saved["names"] != NAMES:
        raise ValueError(f"{path} was trained with other inputs or actions")
    net = Network(Shape(**saved["shape"]))
    net.load_state_dict(saved["weights"])
    return net.to(device).eval()


class NetworkPlayer:
    """Plays like the players in tasks/: observation in, action out."""

    def __init__(self, net: Network):
        self.net = net
        self.device = next(net.parameters()).device

    @torch.inference_mode()
    def __call__(self, observation: dict) -> Action:
        e: Encoded = encode(observation)
        index = torch.from_numpy(e.index.astype(np.int64)).to(self.device)
        field = to_fields(index, torch.from_numpy(e.value).to(self.device), torch.zeros_like(index), 1)
        answer = self.net(field, torch.from_numpy(e.globals)[None].to(self.device))
        return to_action(Label(*choose(answer)[0].tolist()))
