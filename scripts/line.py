"""Run the line: feed parts and trays, take back what leaves the belts, judge each tray at the exit line, print the score.
usage: python scripts/line.py [--minutes 5] [--seed 1] [--no-parts] [--no-trays] [--reserve N]
Parts and trays are moved only when nothing can be holding them: a part in the return bin or on the floor, a tray (with what lies on it) at the exit line."""
import argparse
import asyncio
import collections
import json
import math
import random
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cell import layout as L, pool, score
from cell.client import Cell

ap = argparse.ArgumentParser(); ap.add_argument("--minutes", type=float, default=5.); ap.add_argument("--seed", type=int, default=1); ap.add_argument("--no-parts", action="store_true"); ap.add_argument("--no-trays", action="store_true")
ap.add_argument("--reserve", type=int, default=0, help="keep this many parts (the highest numbers) out of the feed, for scripts/set_tray.py to place by hand"); ap.add_argument("--sweep-s", type=float, default=1.); a = ap.parse_args()
rng = random.Random(a.seed)


class Clock:
    """Simulated time between status reads, carried forward by the wall clock."""
    def __init__(self, c):
        self.c = c; self.sim = self.wall = 0.; self.rate = 1.

    async def sync(self):
        w0 = time.monotonic(); s = await self.c.now(); w = (w0 + time.monotonic()) / 2
        if self.wall and w - self.wall > .5:
            self.rate = .7 * self.rate + .3 * (s - self.sim) / (w - self.wall)
        self.sim, self.wall = s, w

    def now(self):
        return self.sim + (time.monotonic() - self.wall) * self.rate


async def main():
    c = await Cell.connect(); ck = Clock(c); await ck.sync(); t_end = ck.now() + a.minutes * 60
    names = pool.parts(); reserved = set(names[len(names) - a.reserve:]) if a.reserve else set()
    free_p, free_t = collections.deque(n_ for n_ in names if n_ not in reserved), collections.deque(pool.trays())
    on_belt, out, on_trays, last_tray = {}, set(reserved), {}, {}  # part -> time fed; parts somewhere in the cell; tray -> time fed; part -> the tray it was last seen on
    n = collections.Counter(); trays_log, sweeps, travels = [], [], []; turn = 0; checked = {}; placed_by_hand = set(); hand_check = 0.; next_p = ck.now() + 1.; next_t = ck.now() + 1.

    async def park(name):
        await c.put(name, *pool.park(name)); last_tray.pop(name, None)
        if name in reserved:
            out.add(name); placed_by_hand.discard(name)  # waits to be placed by hand again
        else:
            (free_p if name[0] == "p" else free_t).append(name)

    def tray_x(t):
        return pool.TRAY_FEED_X - L.TRAY_V * (ck.now() - on_trays[t])

    async def feed():
        nonlocal next_p, next_t
        if not a.no_parts and ck.now() >= next_p:
            next_p += pool.MIN_GAP_S + rng.expovariate(1 / (60 / pool.PARTS_PER_MIN - pool.MIN_GAP_S))
            if free_p:
                p = free_p.popleft(); await c.put(p, pool.FEED_X, L.INFEED_Y + rng.uniform(-L.SPREAD / 2, L.SPREAD / 2), L.INFEED_Z + .001, rng.uniform(-math.pi, math.pi)); on_belt[p] = ck.now(); n["parts fed"] += 1
            else:
                n["no free part"] += 1
        if not a.no_trays and ck.now() >= next_t:
            next_t += pool.TRAY_PERIOD_S
            if free_t:
                t = free_t.popleft(); await c.put(t, pool.TRAY_FEED_X, L.TRAY_Y, L.TRAY_BELT_Z + .0005); on_trays[t] = ck.now(); n["trays fed"] += 1
            else:
                n["no free tray"] += 1

    def waiting(p):
        return p in reserved and p not in placed_by_hand

    async def look(p):
        """One part: take it back if it is in the bin or on the floor; else return its pose if it is over the tray belt."""
        pp, Rp = await c.pose(p)
        if p in reserved and abs(pp[0] - pool.park(p)[0]) < .05 and abs(pp[1] - pool.park(p)[1]) < .05:
            return  # a part kept back for the helper, still at its waiting place
        if pp[2] < L.TRAY_BELT_Z - .15:  # below both belts
            in_bin = pp[0] > L.BELT_X[1] - .05 and abs(pp[1] - L.INFEED_Y) < .25 and pp[2] > .25
            n["returned by the bin" if in_bin else "found on the floor"] += 1; (None if in_bin else print("FLOOR", p, [round(v, 3) for v in pp], flush=True)); on_belt.pop(p, None); out.discard(p); await park(p); return
        if p in on_belt:
            if pp[0] < L.BELT_X[1] - .1 and abs(pp[2] - L.INFEED_Z) < .01 and ck.now() - on_belt[p] < 20:
                return  # still riding
            del on_belt[p]; out.add(p)
        if abs(pp[1] - L.TRAY_Y) < score.HALF_Y and pp[2] < L.TRAY_BELT_Z + .08:
            return p, (pp, Rp)

    async def read_tray(t, parts):
        """The tray before, the given parts, the tray after. Returns (tray pose after, {part: pose}, tray travel between its two reads)."""
        before = await c.pose(t); poses = await asyncio.gather(*[c.pose(p) for p in parts]); after = await c.pose(t); return after, dict(zip(parts, poses)), max(0., before[0][0] - after[0][0])

    async def sweep():
        """Between exits. The world answers about one command per simulation loop, so this stays small: parts due for their return-bin check, parts not yet
        found on a tray, and then ONE tray (taken in turn) with the parts last seen on it, for the order rule."""
        nonlocal turn
        t0 = time.monotonic(); due = [p for p, tf in on_belt.items() if ck.now() - tf > 12.] + [p for p in out if last_tray.get(p) is None and not waiting(p)]
        seen = dict(r for r in await asyncio.gather(*[look(p) for p in due[:12]]) if r)
        for p, (pp, _) in seen.items():  # which tray is each part over, by where the trays should be by now
            near = [t for t in on_trays if abs(pp[0] - tray_x(t)) < L.TRAY_PITCH / 2]; last_tray[p] = min(near, key=lambda t: abs(pp[0] - tray_x(t))) if near else None
        with_parts = [t for t in on_trays if any(last_tray.get(p) == t for p in out)]
        if with_parts:
            turn += 1; t = with_parts[turn % len(with_parts)]; mine = [p for p in out if last_tray.get(p) == t]; tray, poses, travel = await read_tray(t, mine); travels.append(travel); checked[t] = ck.now()
            if travel > score.MAX_TRAVEL:
                n["checks too slow to judge"] += 1
            else:
                got, loose = score.tray_state(tray, poses, travel); n["order checks"] += 1
                for p in mine:  # a part that has left this tray (taken out again, knocked off) is looked for afresh
                    if p not in got.values() and p not in [q for q, _, _ in loose]:
                        last_tray[p] = None
                if not score.in_order(got):
                    n["order violations seen"] += 1; print("ORDER", t, sorted(got), "not seated:", [(k, why) for _, k, why in loose], flush=True)
        if due or with_parts:
            sweeps.append((len(due[:12]) + (len(mine) + 2 if with_parts else 0), time.monotonic() - t0))

    async def exits():
        for t in [t for t in on_trays if tray_x(t) <= pool.EXIT_X]:
            mine = [p for p in out if last_tray.get(p, t) in (t, None) and not waiting(p)]; tray, poses, travel = await read_tray(t, mine); got, loose = score.tray_state(tray, poses, travel)
            trays_log.append(dict(tray=t, exit_x=round(tray[0][0], 3), read_travel_mm=round(travel * 1e3, 1), seated=sorted(got), complete=score.complete(got), in_order=score.in_order(got), not_seated=[(k, why) for _, k, why in loose]))
            n["trays out"] += 1; n["trays complete"] += score.complete(got); n["trays out of order at exit"] += not score.in_order(got); print("TRAY", json.dumps(trays_log[-1]), flush=True)
            for p in list(got.values()) + [p for p, _, _ in loose]:
                out.discard(p); on_belt.pop(p, None); await park(p)
            del on_trays[t]; await park(t)

    last = synced = 0.
    while ck.now() < t_end:
        if time.monotonic() - synced > 1.:
            synced = time.monotonic(); await ck.sync()
        await feed(); await exits()
        if reserved and ck.now() - hand_check > 5.:  # has the helper set any of the reserved parts down? One read every few seconds of the first of each set of 8
            hand_check = ck.now()
            for p in sorted(reserved)[::8]:
                if p not in placed_by_hand and (await c.pose(p))[0][2] > .5:
                    placed_by_hand.update(q for q in reserved if int(q[1:]) // 8 == int(p[1:]) // 8)
        if ck.now() - last > a.sweep_s:
            last = ck.now(); await sweep()
        await asyncio.sleep(.05)
    st = await c.status(); sw = sorted(s for _, s in sweeps); tv = sorted(travels)
    print("RESULT", json.dumps(dict(minutes=a.minutes, **n, sweep_s=dict(median=round(sw[len(sw) // 2], 2), worst=round(sw[-1], 2), most_parts=max(k for k, _ in sweeps)) if sw else None,
                                    tray_travel_in_a_check_mm=dict(median=round(tv[len(tv) // 2] * 1e3, 1), worst=round(tv[-1] * 1e3, 1)) if tv else None, clock_rate=round(ck.rate, 3), calls=c.calls, perf=st.get("perf"), still_out=len(out), on_belt=len(on_belt))), flush=True)
    await c.robot.close()


asyncio.run(main())
