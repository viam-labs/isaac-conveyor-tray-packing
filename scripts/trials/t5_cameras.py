"""Trial T5: the three overhead cameras at 1 Hz with the line running (start scripts/line.py first), their cost, and a picture checked against a pose with the world paused. usage: t5_cameras.py OUT_DIR"""
import asyncio
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from viam.components.camera import Camera

from cell.client import Cell, snap

CAMS = ("infeed-camera", "tray-camera", "packed-camera")


async def main():
    out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True); c = await Cell.connect()
    for k in CAMS:
        p = await Camera.from_robot(c.robot, k).get_properties(); i = p.intrinsic_parameters; print("RESULT", k, "intrinsics", json.dumps(dict(w=i.width_px, h=i.height_px, fx=round(i.focal_x_px, 1), fy=round(i.focal_y_px, 1), cx=round(i.center_x_px, 1), cy=round(i.center_y_px, 1))), flush=True)
    print("RESULT perf before reading", json.dumps((await c.status())["perf"]), flush=True); n = 0; t_end = time.monotonic() + 60; took = []
    while time.monotonic() < t_end:  # every camera once a second for a minute
        t0 = time.monotonic(); await asyncio.gather(*[snap(c.robot, k, out / f"{k}_{n % 3}.jpg") for k in CAMS]); took.append(time.monotonic() - t0); n += 1; await asyncio.sleep(max(0., 1. - (time.monotonic() - t0)))
    st = await c.status(); print("RESULT reading 3 cameras at 1 Hz", json.dumps(dict(rounds=n, read_s_median=round(sorted(took)[len(took) // 2], 2), perf=st["perf"], cameras=st.get("cameras"))), flush=True)
    # a picture and the poses of what it shows, taken with the world stopped so that they belong together
    await c.cmd(command="pause"); await asyncio.sleep(.5); shown = {}
    for name in ["t%d" % i for i in range(10)] + ["p%02d" % i for i in range(96)]:
        (x, y, z), R = await c.pose(name)
        if abs(y) < .5 and z > .7:
            shown[name] = [round(x, 4), round(y, 4), round(z, 4), round(__import__("math").degrees(__import__("math").atan2(R[1][0], R[0][0])), 2)]
    for k in CAMS + ("overview-camera",):
        await snap(c.robot, k, out / f"paused_{k}.jpg")
    (out / "paused_poses.json").write_text(json.dumps(shown, indent=1)); await c.cmd(command="play"); print("RESULT paused picture saved with", len(shown), "poses", flush=True)
    for e in ("infeed-eye", "tray-eye", "packed-eye"):
        print("RESULT", e, json.dumps(await c.eye(e), default=str), flush=True)
    await c.robot.close()


asyncio.run(main())
