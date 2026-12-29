"""Trial T3: do the two arms hang where they are configured, hold still, and follow a move? Prints RESULT lines."""
import asyncio
import json
import math
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from viam.components.arm import Arm
from viam.proto.component.arm import JointPositions

from cell.client import Cell, snap


async def main():
    c = await Cell.connect(); out = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    for name in ("arm-upstream", "arm-downstream"):
        arm = Arm.from_robot(c.robot, name); q0 = list((await arm.get_joint_positions()).values); worst = 0.
        for _ in range(12):  # hold for 60 s
            await asyncio.sleep(5); q = list((await arm.get_joint_positions()).values); worst = max(worst, max(abs(a - b) for a, b in zip(q, q0)))
        e = await arm.get_end_position(); print("RESULT", name, "hold", json.dumps(dict(joints_deg=[round(v, 2) for v in q0], worst_drift_deg=round(worst, 3), end_mm=[round(e.x, 1), round(e.y, 1), round(e.z, 1)], end_ov=[round(e.o_x, 3), round(e.o_y, 3), round(e.o_z, 3), round(e.theta, 1)])), flush=True)
        goal = [a + d for a, d in zip(q0, (20, 10, -10, 15, -15, 30))]; t0 = time.monotonic(); s0 = await c.now()
        await arm.move_to_joint_positions(JointPositions(values=goal)); s1 = await c.now(); q = list((await arm.get_joint_positions()).values); e = await arm.get_end_position()
        print("RESULT", name, "move", json.dumps(dict(goal_deg=[round(v, 2) for v in goal], reached_deg=[round(v, 2) for v in q], worst_error_deg=round(max(abs(a - b) for a, b in zip(q, goal)), 3), sim_s=round(s1 - s0, 2), wall_s=round(time.monotonic() - t0, 2), end_mm=[round(e.x, 1), round(e.y, 1), round(e.z, 1)], end_ov=[round(e.o_x, 3), round(e.o_y, 3), round(e.o_z, 3), round(e.theta, 1)])), flush=True)
        await arm.move_to_joint_positions(JointPositions(values=q0))
    st = await c.status(); print("RESULT perf", json.dumps(st.get("perf")), flush=True)
    if out:
        out.mkdir(parents=True, exist_ok=True); await snap(c.robot, "overview-camera", out / "arms_overview.jpg")
    await c.robot.close()


asyncio.run(main())
