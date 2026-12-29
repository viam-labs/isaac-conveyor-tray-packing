"""Write the machine config. usage: python scripts/build_config.py --org ORG_ID --package NAME --version V [--trial] [--out machine.json]"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cell import layout as L, pool, usd

ap = argparse.ArgumentParser(); ap.add_argument("--org", required=True); ap.add_argument("--package", required=True); ap.add_argument("--version", required=True)
ap.add_argument("--module-version", default="0.0.8"); ap.add_argument("--parts", type=int, default=pool.N_PARTS); ap.add_argument("--trays", type=int, default=pool.N_TRAYS); ap.add_argument("--trial", action="store_true"); ap.add_argument("--no-arms", action="store_true"); ap.add_argument("--no-cameras", action="store_true"); ap.add_argument("--cam-scale", type=float, default=1.); ap.add_argument("--camera-idle", type=float, default=.5); ap.add_argument("--render-hz", type=int, default=15); ap.add_argument("--render-quality", default="default"); ap.add_argument("--suction-backend", default="weld"); ap.add_argument("--out", default="machine.json"); a = ap.parse_args()
PKG = "${packages.archive.%s}" % a.package; W = "sim-world"
mm = lambda x, y, z: {"x": round(x * 1e3, 2), "y": round(y * 1e3, 2), "z": round(z * 1e3, 2)}


def eye(name, x, y0, z, reach):
    """A photo-eye whose beam starts at (x, y0, z) and runs across the belt (+y)."""
    return {"name": name, "model": "viam-labs:isaac-sim:photo_eye", "type": "sensor", "frame": {"parent": "world", "translation": mm(x, y0, z), "orientation": {"type": "ov_degrees", "value": {"x": 0, "y": 0, "z": 1, "th": 90}}}, "attributes": {"world": W, "range_m": reach}}


# parts and trays wait on the floor beside the cell until they are fed
props = [{"type": "usd", "name": n, "usd_path": f"{PKG}/part_{i % 8}.usda", "position": list(pool.park(n))} for i, n in enumerate(pool.parts(a.parts))]
props += [{"type": "usd", "name": n, "usd_path": f"{PKG}/tray.usda", "position": list(pool.park(n))} for n in pool.trays(a.trays)]
if a.trial:
    props.append({"type": "usd", "name": "h0", "usd_path": f"{PKG}/hinged.usda", "position": [-1.6, 1.2, .762]})  # a jointed prop cannot be moved by set_prop_pose, so it starts on the 0.75 m/s test belt
world = {"name": W, "model": "viam-labs:isaac-sim:world", "type": "generic", "attributes": {"headless": True, "livestream": False, "usd_stage": f"{PKG}/cell.usda", "physics_dt": 1 / 120, "rendering_dt": (120 // a.render_hz) / 120, "real_time": True, "camera_idle_sec": a.camera_idle, "render_quality": a.render_quality, "world_state_store": "", "props": props}}
ze, zt = L.INFEED_Z + .008, L.TRAY_BELT_Z + .020
DOWN = {"type": "quaternion", "value": {"w": 0, "x": 1, "y": 0, "z": 0}}  # half a turn about x: z points down, x stays along the belts
TOOL = .105  # flange to cup face
comps = [world, eye("infeed-eye", usd.CAM["infeed"]["x"], 0.0, ze, .32), eye("tray-eye", usd.CAM["tray"]["x"], -.25, zt, .24), eye("packed-eye", usd.CAM["packed"]["x"], -.25, zt, .24)]
if a.trial:
    comps.append(eye("infeed-eye-2", -.25, 0.0, ze, .32))
if not a.no_cameras:
    for k, c in usd.CAM.items():  # 2.3 MP sensor with an 8 mm lens: 45.0 degrees across; image x runs along the belts
        comps.append({"name": f"{k}-camera", "model": "viam-labs:isaac-sim:camera", "type": "camera", "frame": {"parent": "world", "translation": mm(c["x"], c["y"], c["z"]), "orientation": DOWN},
                      "attributes": {"world": W, "width": int(1920 * a.cam_scale), "height": int(1200 * a.cam_scale), "fov_deg": 45.0}})
    comps.append({"name": "overview-camera", "model": "viam-labs:isaac-sim:camera", "type": "camera", "frame": {"parent": "world", "translation": mm(2.5, 2.7, 2.15)}, "attributes": {"world": W, "target": [.05, -.15, .95], "width": 1280, "height": 720, "fov_deg": 50.0}})
    comps.append({"name": "close-camera", "model": "viam-labs:isaac-sim:camera", "type": "camera", "frame": {"parent": "world", "translation": mm(1.25, 1.05, 1.45)}, "attributes": {"world": W, "target": [.35, -.02, .88], "width": 1280, "height": 720, "fov_deg": 40.0}})
    if a.trial:
        comps.append({"name": "trial-camera", "model": "viam-labs:isaac-sim:camera", "type": "camera", "frame": {"parent": "world", "translation": mm(0, 3.2, 2.2)}, "attributes": {"world": W, "target": [0, 1.2, .76], "width": 1280, "height": 720, "fov_deg": 60.0}})
if not a.no_arms:
    for name, x in zip(("upstream", "downstream"), usd.ARM_X):  # the cell's two arms hang from the gantry beam; "upstream" is first along the infeed belt
        comps.append({"name": f"arm-{name}", "model": "viam-labs:isaac-sim:arm", "type": "arm", "frame": {"parent": "world", "translation": mm(x, usd.ARM_Y, L.INFEED_Z + usd.ARM_H), "orientation": DOWN},
                      "attributes": {"world": W, "asset": "ur5e", "initial_joint_positions_deg": [72.77, 64.0, -132.49, -21.51, 90.0, 17.23], "max_joint_deg_s": 180}})
        comps.append({"name": f"vacuum-{name}", "model": "viam-labs:isaac-sim:gripper", "type": "gripper", "frame": {"parent": f"arm-{name}", "translation": {"x": 0, "y": 0, "z": TOOL * 1e3}},
                      "attributes": {"world": W, "arm": f"arm-{name}", "asset": "suction", "local_position": [0, 0, 0], "cup_radius_m": .012, "cup_height_m": TOOL, "reach_m": .004, "suction_backend": a.suction_backend}})
cfg = {"modules": [{"type": "registry", "name": "isaac-sim", "module_id": "viam-labs:isaac-sim", "version": a.module_version, "first_run_timeout": "2h0m0s"}],
       "packages": [{"name": a.package, "package": f"{a.org}/{a.package}", "type": "archive", "version": a.version}],
       "components": comps, "services": []}
Path(a.out).write_text(json.dumps(cfg, indent=1)); print("wrote", a.out, len(comps), "components", len(props), "props")
