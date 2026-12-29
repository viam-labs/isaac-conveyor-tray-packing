"""Trial T1: do belts made by surface velocity in the cell's USD carry things, before and after a world reset? Prints RESULT lines."""
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from cell import layout as L
from cell.client import Cell, tilt_of, yaw_of

TRIAL_BELT = dict(y=1.2, z=.758, x0=-2.0, x1=2.0, v=.75)


async def speed(c, name, start, dist, v, label):
    """Set the prop down at rest, let the belt take it up, then time it over `dist`. Returns bounds on the speed from the bracketing sim times."""
    await c.put(name, *start); await asyncio.sleep(max(.6, .05 / abs(v)))
    a0, a1, pa, _ = await c.timed_pose(name); await asyncio.sleep(dist / abs(v))
    b0, b1, pb, Rb = await c.timed_pose(name); dx = pb[0] - pa[0]
    lo, hi = dx / (b1 - a0), dx / (b0 - a1); mid = (lo + hi) / 2
    print("RESULT", label, json.dumps(dict(want=v, speed=round(mid, 4), bounds=[round(lo, 4), round(hi, 4)], error_pct=round(100 * (mid / v - 1), 2), travelled_m=round(dx, 3), drift_y_mm=round((pb[1] - pa[1]) * 1e3, 2), z_mm=round(pb[2] * 1e3, 2), tilt_deg=round(tilt_of(Rb), 2), read_ms=round((a1 - a0) * 1e3))), flush=True)
    return mid


async def one_round(c, tag):
    st = await c.status(); print("RESULT", tag, "status", json.dumps({k: st.get(k) for k in ("sim_time", "playing", "perf")}, default=str)[:600], flush=True)
    await speed(c, "p00", (-1.8, L.INFEED_Y, L.INFEED_Z + .001), 3.0, L.INFEED_V, f"{tag} part on the infeed belt")
    await speed(c, "t0", (1.6, L.TRAY_Y, L.TRAY_BELT_Z + .001), .3, -L.TRAY_V, f"{tag} tray on the tray belt")
    b = TRIAL_BELT; await speed(c, "p01", (b["x0"] + .15, b["y"], b["z"] + .001), 3.0, b["v"], f"{tag} part on the 0.75 m/s belt")
    await asyncio.sleep(3.0); p, R = await c.pose("p01")  # it has left the belt and slid to a stop on the plate
    print("RESULT", tag, "part slid onto the end plate", json.dumps(dict(past_belt_end_mm=round((p[0] - b["x1"]) * 1e3, 1), z_mm=round(p[2] * 1e3, 1), yaw_deg=round(__import__("math").degrees(yaw_of(R)), 1))), flush=True)
    try:
        await speed(c, "h0", (b["x0"] + .25, b["y"], b["z"] + .002), 2.5, b["v"], f"{tag} hinged item on the 0.75 m/s belt")
    except Exception as e:
        print("RESULT", tag, "hinged item failed:", str(e)[:200], flush=True)
    # eyes: counts after one part and one tray have passed
    for e in ("infeed-eye", "infeed-eye-2", "tray-eye", "packed-eye"):
        try:
            print("RESULT", tag, e, json.dumps(await c.eye(e), default=str)[:200], flush=True)
        except Exception as ex:
            print("RESULT", tag, e, "failed:", str(ex)[:150], flush=True)


async def main():
    c = await Cell.connect(); print("connected", flush=True)
    await one_round(c, "first")
    # a part left still for 30 s (it falls asleep), then set on the belt
    await c.put("p02", -2.3, 1.2, .759); await asyncio.sleep(30); await speed(c, "p02", (-1.8, L.INFEED_Y, L.INFEED_Z + .001), 1.2, L.INFEED_V, "part that had been at rest for 30 s")
    print("RESULT reset:", json.dumps(await c.cmd(command="reset"), default=str)[:200], flush=True); await asyncio.sleep(5)
    await one_round(c, "after reset")
    print("RESULT park:", json.dumps(await c.cmd(command="park_props"), default=str)[:120]); print("DONE calls", c.calls, flush=True); await c.robot.close()


asyncio.run(main())
