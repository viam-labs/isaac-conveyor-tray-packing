"""Trial T6: the keyed fit. Parts are let go 3 mm above the pockets of a tray standing on a still table: the right way with small errors, and the wrong ways. Prints RESULT lines and the resting poses."""
import asyncio
import json
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from cell import layout as L
from cell.client import Cell, tilt_of, yaw_of

TABLE = (-.45, -.82, .80); FLOOR = L.TRAY[2] - L.POCKET_DEPTH; rng = random.Random(5); PARTS = [f"p{i:02d}" for i in range(88, 96)]


async def round_(c, cases):
    """cases: 8 of (yaw, flip, dx, dy, dyaw). Returns per case (height of the part's origin above the pocket floor mm, tilt deg, yaw error deg, offset across mm, offset along mm)."""
    await c.put("t9", TABLE[0], TABLE[1], TABLE[2] + .001); await asyncio.sleep(.7); (tx, ty, tz), Rt = await c.pose("t9")
    await asyncio.gather(*[c.put(p, tx + L.pockets()[k][0] + dx, ty + L.pockets()[k][1] + dy, tz + L.TRAY[2] + .003 + (L.PART[2] if flip else 0.), yaw + dyaw, flip) for k, (p, (yaw, flip, dx, dy, dyaw)) in enumerate(zip(PARTS, cases))])
    await asyncio.sleep(2.5); poses = await asyncio.gather(*[c.pose(p) for p in PARTS]); out = []
    for k, ((x, y, z), R) in enumerate(poses):
        px, py = L.pockets()[k]; out.append((round((z - tz - FLOOR) * 1e3, 2), round(tilt_of(R), 2), round(math.degrees((yaw_of(R) + math.pi) % (2 * math.pi) - math.pi), 2), round((y - ty - py) * 1e3, 2), round((x - tx - px) * 1e3, 2)))
    await asyncio.gather(*[c.put(p, -1.0 + i * .09, -5.5, .002) for i, p in enumerate(PARTS)]); return out


def seated(r, z_tol=.6, tilt_tol=2.5):
    h, tilt, yaw, across, along = r; return abs(h) <= z_tol and tilt <= tilt_tol and abs(yaw) <= 3. and abs(across) <= 1.2 and abs(along) <= 20.


async def main():
    c = await Cell.connect(); right = []
    for _ in range(12):
        right += await round_(c, [(0., False, rng.uniform(-.0015, .0015), rng.uniform(-.0015, .0015), math.radians(rng.uniform(-2, 2))) for _ in range(8)])
    ok = sum(seated(r) for r in right); H = [r[0] for r in right]; T = [r[1] for r in right]; Y = [abs(r[2]) for r in right]; A = [abs(r[3]) for r in right]; X = [abs(r[4]) for r in right]
    print("RESULT right way", json.dumps(dict(seated=ok, of=len(right), height_mm=[min(H), max(H)], tilt_deg_max=max(T), yaw_deg_max=max(Y), across_mm_max=max(A), along_mm_max=max(X), not_seated=[r for r in right if not seated(r)][:8])), flush=True)
    wrong = []
    for cases in ([(math.pi, False)] * 8, [(math.pi, False)] * 8, [(math.pi / 2, False)] * 8, [(-math.pi / 2, False)] * 8, [(0., True)] * 4 + [(math.pi, True)] * 4, [(math.pi / 2, True)] * 4 + [(-math.pi / 2, True)] * 4):
        res = await round_(c, [(y, f, rng.uniform(-.001, .001), rng.uniform(-.001, .001), math.radians(rng.uniform(-1, 1))) for y, f in cases]); wrong += [(round(math.degrees(y)), f, r) for (y, f), r in zip(cases, res)]
    bad = [w for w in wrong if seated(w[2])]
    print("RESULT wrong ways", json.dumps(dict(not_seated=len(wrong) - len(bad), of=len(wrong), seated_wrongly=bad[:8], examples=[wrong[0], wrong[16], wrong[32], wrong[40], wrong[44]])), flush=True)
    await c.put("t9", -1.0 + 4 * .36, -5.96, .002); await c.robot.close()


asyncio.run(main())
