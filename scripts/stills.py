"""Triggered stills: save one picture from a station's camera each time its photo-eye counts a new item.
usage: python scripts/stills.py OUT_DIR [--minutes 5] [--poll-hz 5] [--keep 30]   (run scripts/line.py at the same time so that parts and trays arrive)
Prints the simulator's real-time factor while it runs."""
import argparse
import asyncio
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cell.client import Cell, snap

ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("--minutes", type=float, default=5.); ap.add_argument("--poll-hz", type=float, default=5.); ap.add_argument("--keep", type=int, default=30, help="pictures kept per station (the newest)")
ap.add_argument("--always", action="store_true", help="ignore the photo-eyes and read every camera once a second"); a = ap.parse_args()
STATIONS = {"infeed": ("infeed-eye", "infeed-camera"), "tray": ("tray-eye", "tray-camera"), "packed": ("packed-eye", "packed-camera")}


async def main():
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True); c = await Cell.connect(); seen = {k: None for k in STATIONS}; shots = {k: 0 for k in STATIONS}; took = []; rtf = []; t_end = time.monotonic() + a.minutes * 60; t_perf = 0.

    async def station(k):
        eye, cam = STATIONS[k]; count = int((await c.eye(eye))["count"]) if not a.always else (seen[k] or 0) + 1
        if seen[k] is not None and count > seen[k]:
            t0 = time.monotonic(); await snap(c.robot, cam, out / f"{k}_{shots[k] % a.keep:03d}.jpg"); took.append(time.monotonic() - t0); shots[k] += 1
        seen[k] = count

    while time.monotonic() < t_end:
        t0 = time.monotonic(); await asyncio.gather(*[station(k) for k in STATIONS])
        if t0 - t_perf > 10.:
            t_perf = t0; rtf.append((await c.status())["perf"]["real_time_factor"])
        await asyncio.sleep(max(0., (1. if a.always else 1 / a.poll_hz) - (time.monotonic() - t0)))
    st = await c.status(); tk = sorted(took)
    print("RESULT", json.dumps(dict(minutes=a.minutes, pictures=shots, eye_counts={k: int((await c.eye(e))["count"]) for k, (e, _) in STATIONS.items()}, picture_s=dict(median=round(tk[len(tk) // 2], 2), worst=round(tk[-1], 2)) if tk else None,
                                    real_time_factor=dict(mean=round(sum(rtf) / len(rtf), 3), lowest=round(min(rtf), 3), samples=len(rtf)), settings=st.get("settings"), cameras=st.get("cameras"))), flush=True)
    await c.robot.close()


asyncio.run(main())
