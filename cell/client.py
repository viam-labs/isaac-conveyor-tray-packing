"""Talk to the running cell through the Viam SDK: the world's commands and the photo-eyes. Needs VIAM_ADDRESS, VIAM_API_KEY_ID, VIAM_API_KEY."""
import asyncio
import math
import os
import time

from viam.components.arm import Arm  # noqa: F401  (the SDK only makes clients for the component types imported before it connects)
from viam.components.camera import Camera
from viam.components.generic import Generic
from viam.components.gripper import Gripper  # noqa: F401
from viam.components.sensor import Sensor
from viam.robot.client import RobotClient


class Cell:
    def __init__(self, robot, world="sim-world"):
        self.robot = robot; self.world = Generic.from_robot(robot, world); self.calls = 0

    @classmethod
    async def connect(cls, wait_s=600):
        opts = RobotClient.Options.with_api_key(api_key=os.environ["VIAM_API_KEY"], api_key_id=os.environ["VIAM_API_KEY_ID"]); t0 = time.time()
        while True:
            try:
                robot = await RobotClient.at_address(os.environ["VIAM_ADDRESS"], opts); c = cls(robot); await c.status(); n = -1
                while len(robot.resource_names) != n:  # right after a start the components come up one by one: wait until the list stops growing
                    n = len(robot.resource_names); await asyncio.sleep(6); await robot.refresh()
                return c
            except Exception as e:  # the machine is still booting
                if time.time() - t0 > wait_s:
                    raise
                print("waiting for the cell:", str(e)[:100], flush=True); await asyncio.sleep(10)

    async def cmd(self, **kw):
        self.calls += 1; return await self.world.do_command(kw)

    async def status(self):
        return await self.cmd(command="status")

    async def now(self):
        """Simulated time in seconds."""
        return float((await self.status())["sim_time"])

    async def pose(self, name):
        """(x, y, z), rotation matrix rows, for a prop."""
        r = (await self.cmd(command="get_prop_pose", prop=name))["pose"]; w, x, y, z = r["orientation_wxyz"]
        R = [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]
        return tuple(map(float, r["position"])), R

    async def timed_pose(self, name):
        """A pose with the simulated time just before and just after the read."""
        t0 = await self.now(); p, R = await self.pose(name); t1 = await self.now(); return t0, t1, p, R

    async def put(self, name, x, y, z, yaw=0., flip=False):
        q = [math.cos(yaw / 2), 0., 0., math.sin(yaw / 2)] if not flip else [0., math.cos(yaw / 2), math.sin(yaw / 2), 0.]
        return await self.cmd(command="set_prop_pose", prop=name, position=[float(x), float(y), float(z)], orientation_wxyz=q)

    async def eye(self, name):
        return await Sensor.from_robot(self.robot, name).get_readings()


from cell.score import tilt_of, yaw_of  # noqa: E402,F401


async def snap(robot, camera, path):
    """Save one image from a camera component."""
    cam = Camera.from_robot(robot, camera); imgs, _ = await cam.get_images(); Path(path).write_bytes(imgs[0].data); return path


from pathlib import Path  # noqa: E402
