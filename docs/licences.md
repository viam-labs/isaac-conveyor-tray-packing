# Assets and their licences

| Asset | Where it comes from | Licence | In this repository |
|---|---|---|---|
| Part, tray, belts, edge strips, guide rails, return bin, frames, gantry, tunnels, camera stations, guarding, floor, walls, lights (`assets/*.usda`) | written by `cell/usd.py` | Apache 2.0 | yes |
| Textures: belts, concrete, aluminium, part plastic, tray, two labels (`assets/tex/*.png`) | drawn by `scripts/make_textures.py` from random numbers; no source images | Apache 2.0 | yes |
| Label text and codes on the part | made up; not a real product, name or code | Apache 2.0 | yes |
| OmniPBR material | named in the asset files; supplied by the Isaac Sim installation that renders them | NVIDIA | no (reference by name only) |
| Arm model (`ur5e`) | loaded by the `viam-labs:isaac-sim` module from NVIDIA's asset server when the simulation starts | NVIDIA Isaac Sim asset terms | no |
| Arm kinematics | served by the module | the module's | no |

`tests/test_assets.py` checks that no file under `assets/` points outside the folder, at a home directory, or at an NVIDIA path.
