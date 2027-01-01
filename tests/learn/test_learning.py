"""From situations to a network that answers like the script."""

from dataclasses import asdict

import pytest
import torch

from learn import data, seeds
from learn.actions import to_label
from learn.encoding import CHANNELS, GLOBALS
from learn.network import Network, NetworkPlayer, Shape, load, save
from learn.play import Job, Played
from learn.train import DIFFERS, chances, draw, train
from tasks.episode import Action
from tasks.teacher import script

SMALL = Shape(width=32)


@pytest.fixture
def file(situations, tmp_path):
    path = tmp_path / "train.jsonl.gz"
    episode = Played(Job("noise", 7, 2), "belt_gap", trace=[t | {"disturbed": False} for _, t in situations],
                     observations=[o for o, _ in situations])
    assert data.write(path, [episode]) == len(situations)
    return path


def test_a_batch_is_what_was_stored(situations, file):
    samples = data.load([file])
    assert len(samples) == len(situations)
    chosen = torch.tensor([5, 0, 5, len(samples) - 1])
    field, globals_, label = samples.batch(chosen)
    for i, n in enumerate(chosen.tolist()):
        one = data.encode(situations[n][0])
        assert field[i].flatten()[torch.from_numpy(one.index).long()].tolist() == one.value.tolist()
        assert (field[i] != 0).sum() == len(one.index)
        assert globals_[i].tolist() == one.globals.tolist()
        assert label[i].tolist() == list(to_label(Action(**situations[n][1]["script"])))
    # The second time it comes from the file beside it, and is the same.
    assert all(torch.equal(getattr(samples, k), getattr(data.load([file]), k)) for k in vars(samples))


def test_relabel_asks_the_script_again(situations, file, tmp_path, monkeypatch):
    monkeypatch.setattr(data, "script", lambda o: Action("done"))
    data.relabel(file, tmp_path / "new.jsonl.gz")
    rows = list(data.read(tmp_path / "new.jsonl.gz"))
    assert [r["observation"] for r in rows] == [o for o, _ in situations]
    assert {r["answer"]["kind"] for r in rows} == {"done"}


@pytest.mark.skipif(not torch.cuda.is_available(), reason="needs the graphics card")
def test_it_learns_a_few_situations_by_heart_and_plays_them(situations, file, tmp_path):
    samples = data.load([file]).first(64)
    candidates = train(samples, samples, tmp_path, seed=0, steps=300, shape=SMALL, check_every=100)
    assert [c.name for c in candidates] == ["step189.pt", "step226.pt", "step263.pt", "step300.pt"]
    player = NetworkPlayer(load(candidates[-1]))
    assert [player(o) for o, _ in situations[:64]] == [script(o) for o, _ in situations[:64]]


def test_only_a_disagreement_of_the_network_itself_counts(situations, tmp_path):
    o, t = next((o, t) for o, t in situations if t["script"]["kind"] != "done")
    other = asdict(Action("done"))
    trace = [t | {"did": did, "disturbed": disturbed}
             for did, disturbed in ((other, False), (t["script"], False), (other, True))]
    for player, expected in (("a/model.pt", [True, False, False]), ("noise", [False] * 3)):
        path = tmp_path / f"{player[:1]}.jsonl.gz"
        data.write(path, [Played(Job(player, 7, 2), "belt_gap", trace=trace, observations=[o] * 3)])
        assert data.load([path]).differs.tolist() == expected


@pytest.mark.skipif(not torch.cuda.is_available(), reason="needs the graphics card")
def test_waiting_changes_nothing_that_is_learned(file, tmp_path, monkeypatch):
    samples, drawn = data.load([file]), []
    monkeypatch.setattr("learn.train.draw", lambda *a: drawn.append(draw(*a)) or drawn[-1])
    weights = []
    for share in (1.0, 0.5):
        path = train(samples, samples, tmp_path / str(share), seed=3, steps=60, shape=SMALL, check_every=30,
                     gpu_share=share)[-1]
        weights.append(load(path).state_dict())
    assert len(drawn) == 120 and all(torch.equal(a, b) for a, b in zip(drawn[:60], drawn[60:], strict=True))
    assert all(torch.equal(v, weights[1][k]) for k, v in weights[0].items())


def test_draw_follows_the_weights():
    torch.manual_seed(0)
    drawn = draw(torch.cumsum(torch.tensor([1.0, 10.0, 1.0, 0.0]).double(), 0), 12_000)
    counts = torch.bincount(drawn, minlength=4).tolist()
    assert counts[3] == 0 and 9_500 < counts[1] < 10_500 and min(counts[0], counts[2]) > 800


def test_every_tile_sees_the_whole_field():
    """Otherwise a chain across the field cannot be understood."""
    net = Network(Shape(width=8)).double()
    for m in net.modules():  # only the reach counts, not what the weights happen to be
        if isinstance(m, torch.nn.Conv2d):
            torch.nn.init.constant_(m.weight, 1e-3)
    net.eval()
    field = torch.zeros(1, len(CHANNELS), 32, 32, dtype=torch.double, requires_grad=True)
    answer = net(field, torch.zeros(1, len(GLOBALS), dtype=torch.double))
    answer.where[0, 0].backward()  # "place" in one corner
    assert field.grad[0, :, 31, 31].abs().sum() > 0


def test_a_model_for_other_inputs_is_refused(tmp_path, monkeypatch):
    save(Network(SMALL), tmp_path / "old.pt")
    monkeypatch.setattr("learn.network.NAMES", {"channels": ["other"]})
    with pytest.raises(ValueError, match="other inputs or actions"):
        load(tmp_path / "old.pt", "cpu")


def test_seeds_never_overlap():
    ranges = [seeds.TRAIN, seeds.DAGGER, seeds.VALIDATION, seeds.TEST, seeds.TEST_REAL, seeds.TEST_PAIRS]
    for i, a in enumerate(ranges):
        assert all(a.stop <= b.start for b in ranges[i + 1:])
    assert seeds.TRAIN.start >= 1_000_000  # below: tasks/
    with pytest.raises(ValueError, match="do not fit"):
        seeds.take(seeds.TEST, 49_999, 2)


def test_every_group_comes_up_equally_often():
    differs = torch.tensor([False, False, False, True, False])
    chance = torch.diff(chances(differs, [4, 1]), prepend=torch.zeros(1))
    assert chance[:4].sum().item() == pytest.approx(1) and chance[4].item() == pytest.approx(1)
    assert (chance[3] / chance[0]).item() == pytest.approx(DIFFERS)


def test_samples_together_are_the_samples(file):
    samples = data.load([file])
    both, n = data.together([samples.first(7), samples]), len(samples)
    assert len(both) == 7 + n
    for mine, its in zip(both.batch(torch.tensor([6, 7, 6 + n])), samples.batch(torch.tensor([6, 0, n - 1])), strict=True):
        assert torch.equal(mine, its)
