"""Does a jointed item (three slabs, two hinges) ride a belt? Its pose cannot be read and it cannot be moved by set_prop_pose, so it starts on the test belt
(a world reset puts it back there) and this saves pictures. usage: hinged.py OUT_DIR"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from cell.client import Cell, snap


async def main():
    out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True); c = await Cell.connect(); await asyncio.sleep(20)  # let every component come up before the first reset
    for tag in ("reset1", "reset2"):
        print("RESULT reset", await c.cmd(command="reset"), flush=True); await c.put("p05", -1.6, 1.38, .759)  # a plain part beside it on the same belt, for comparison
        for i in range(5):
            t = await c.now(); await snap(c.robot, "trial-camera", out / f"hinged_{tag}_{i}.jpg"); print("RESULT picture", tag, i, "sim time", round(t, 2), "part x", round((await c.pose("p05"))[0][0], 3), flush=True); await asyncio.sleep(.3)
    await c.robot.close()


asyncio.run(main())
