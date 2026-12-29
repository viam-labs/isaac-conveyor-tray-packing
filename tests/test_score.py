"""The seating rule against made-up poses, including the time skew of reading a moving tray. Run: python -m pytest tests"""
import math
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from cell import layout as L, score


def rz(a):
    return [[math.cos(a), -math.sin(a), 0.], [math.sin(a), math.cos(a), 0.], [0., 0., 1.]]


def rx(a):
    return [[1., 0., 0.], [0., math.cos(a), -math.sin(a)], [0., math.sin(a), math.cos(a)]]


def mul(A, B):
    return [[sum(A[i][k] * B[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def tray_at(x, yaw=0.):
    return (x, L.TRAY_Y, L.TRAY_BELT_Z), rz(yaw)


def part_in(tray, k, dx=0., dy=0., dz=0., yaw=0., tilt=0.):
    (tx, ty, tz), R = tray; px, py = L.pockets()[k - 1]; a = score.yaw_of(R); x = tx + (px + dx) * math.cos(a) - (py + dy) * math.sin(a); y = ty + (px + dx) * math.sin(a) + (py + dy) * math.cos(a)
    return (x, y, tz + score.FLOOR + dz), mul(rz(a + yaw), rx(math.radians(tilt)))


def test_seated_parts_in_every_pocket_at_any_read_skew():
    rng = random.Random(1)
    for _ in range(300):
        yaw = rng.uniform(-.012, .012); travel = rng.uniform(0., score.MAX_TRAVEL); x = rng.uniform(-1., 1.5); before = tray_at(x + travel, yaw); after = tray_at(x, yaw)
        for k in range(1, 9):
            at_read = tray_at(x + rng.uniform(0., travel), yaw)  # where the tray really was when this part was read
            p = part_in(at_read, k, rng.uniform(-.00075, .00075), rng.uniform(-.00075, .00075), rng.uniform(-.0001, .0002), math.radians(rng.uniform(-1.3, 1.3)), rng.uniform(0, 1.3))
            assert score.judge(after, p, before[0][0] - after[0][0]) == (k, True, "seated")


def test_wrong_ways_are_not_seated():
    t = tray_at(0.)
    assert score.judge(t, part_in(t, 3, yaw=math.pi, tilt=12., dz=.0055))[1] is False       # half a turn: lies tilted on the key
    assert score.judge(t, part_in(t, 3, yaw=math.pi / 2, dz=.012))[1] is False              # quarter turn: lies on top of the tray
    assert score.judge(t, part_in(t, 3, tilt=180., dz=.022))[1] is False                    # flipped
    assert score.judge(t, part_in(t, 3, tilt=13., dz=.0044))[1] is False                    # right way but wedged on the lead-in
    assert score.judge(t, part_in(t, 3, dy=.002))[1] is False                               # not inside the walls


def test_part_on_the_next_tray_is_not_counted():
    t = tray_at(0.); other = tray_at(L.TRAY_PITCH)
    for k in range(1, 9):
        assert score.judge(t, part_in(other, k), score.MAX_TRAVEL)[2] in ("not on this tray",) or score.judge(t, part_in(other, k), score.MAX_TRAVEL)[1] is False
    got, loose = score.tray_state(t, {f"p{k}": part_in(other, k) for k in range(1, 9)}, score.MAX_TRAVEL); assert got == {}


def test_complete_and_order():
    t = tray_at(.3, .005); parts = {f"p{k}": part_in(t, k) for k in range(1, 9)}; got, loose = score.tray_state(t, parts); assert score.complete(got) and score.in_order(got) and not loose
    del parts["p2"]; got, _ = score.tray_state(t, parts); assert not score.complete(got) and not score.in_order(got)
    parts = {f"p{k}": part_in(t, k) for k in (1, 2, 3)}; got, _ = score.tray_state(t, parts); assert score.in_order(got) and not score.complete(got)
    parts["p9"] = part_in(t, 5, yaw=math.pi, tilt=12., dz=.0055); got, loose = score.tray_state(t, parts); assert sorted(got) == [1, 2, 3] and loose[0][1] == 5
