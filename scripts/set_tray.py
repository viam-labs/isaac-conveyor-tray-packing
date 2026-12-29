"""Test helper: set parts into the pockets of a tray that is riding the tray belt, to show and test the end state.
usage: python scripts/set_tray.py TRAY [--mode good|turned|gap] [--first 72] [--pockets 8]
good: all 8 seated; turned: pocket 5's part half a turn round; gap: pocket 2 left empty. Parts that miss (the tray moves while they are being set) are set again."""
import argparse
import asyncio
import math
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cell import layout as L, score
from cell.client import Cell

ap = argparse.ArgumentParser(); ap.add_argument("tray"); ap.add_argument("--mode", default="good"); ap.add_argument("--first", type=int, default=72, help="number of the first of the 8 parts to use"); ap.add_argument("--pockets", type=int, default=8, help="fill only pockets 1 to this number"); a = ap.parse_args()


async def main():
    c = await Cell.connect(); want = {k: f"p{a.first + k:02d}" for k in range(a.pockets) if not (a.mode == "gap" and k == 1)}; todo = dict(want); lead = .15
    for attempt in range(1, 6):
        t0 = time.monotonic(); (tx, ty, tz), R = await c.pose(a.tray); rtt = time.monotonic() - t0; yaw = score.yaw_of(R); tx -= L.TRAY_V * (rtt / 2 + lead)  # where the tray will be when the parts arrive
        t1 = time.monotonic(); await asyncio.gather(*[c.put(p, tx + L.pockets()[k][0] * math.cos(yaw) - L.pockets()[k][1] * math.sin(yaw), ty + L.pockets()[k][0] * math.sin(yaw) + L.pockets()[k][1] * math.cos(yaw), tz + L.TRAY[2] + .003,
                                                           yaw + (math.pi if a.mode == "turned" and k == 4 else 0.)) for k, p in todo.items()]); lead = .5 * lead + .5 * (time.monotonic() - t1) / 2
        await asyncio.sleep(1.5); before = await c.pose(a.tray); poses = await asyncio.gather(*[c.pose(p) for p in want.values()]); after = await c.pose(a.tray)
        got, _ = score.tray_state(after, dict(zip(want.values(), poses)), max(0., before[0][0] - after[0][0])); todo = {k: p for k, p in want.items() if got.get(k + 1) != p and not (a.mode == "turned" and k == 4)}
        print("RESULT attempt", attempt, "seated pockets", sorted(got), "still to set", sorted(k + 1 for k in todo), "set took", round(2 * lead, 2), "s", flush=True)
        if not todo:
            break
    await c.robot.close()


asyncio.run(main())
