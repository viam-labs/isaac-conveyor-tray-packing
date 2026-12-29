# Conveyor tray packing: an Isaac Sim cell for Viam

A packing cell that runs in the Viam simulation sandbox on the [`viam-labs:isaac-sim`](https://app.viam.com/module/viam-labs/isaac-sim) module.
Keyed parts arrive on a fast conveyor. Empty keyed trays arrive on a slow one. The task is to pack the parts into the trays, each part the one way it fits, in pocket order.

The repository holds the cell and the task: the scene, the machine config, the scripts that feed the line and score it. It does not hold a program that does the packing; that is yours to write.

![The cell](docs/img/overview.jpg)

## The task

- **Parts** arrive on the infeed belt at 0.40 m/s, about 52 a minute, at random spacing, anywhere across a 160 mm band of the belt, at any yaw, top side up.
- **Trays** arrive on the tray belt at 0.03 m/s, one every 13.3 s, running the opposite way. A tray has 2 x 4 pockets.
- **A part fits a pocket one way only.** The part is a 60 x 40 x 16 mm housing with one corner cut off; each pocket has a matching key in one corner. Half a turn round, the part lies tilted on the key. A quarter turn round, it lies on top of the tray.
- **Fill each tray in order.** Pockets are numbered 1 to 8 from the tray's leading end, column by column; in each column the pocket farther from the infeed belt comes first. At every moment the filled pockets of a tray must be 1, 2, ... k with no gap.
- **Surplus is allowed.** More parts arrive than the trays need (52 a minute against 36 pockets a minute). Parts that are not picked ride off the end of the infeed belt into the return bin.
- The cell's two arms hang from a gantry beam beside the belts, each with a vacuum tool. They are part of the cell.

![A part on the infeed belt, as the infeed camera sees it](docs/img/infeed_still.jpg)

### What counts as done

A tray is judged when its centre passes the **exit line** at x = -1.00 m, shortly before the end of the tray belt. It is **complete** when all 8 pockets hold a part that is **seated**:

| A part is seated in a pocket when | Limit |
|---|---|
| its underside is on the pocket floor | within 0.6 mm |
| it lies flat, top side up | tilt under 2.5 degrees |
| it is turned the same way as the tray | within 3 degrees |
| it is centred across the tray | within 1.2 mm |
| it is at that pocket along the tray | within 20 mm (this only says which pocket; the pocket walls hold a flat part to 0.75 mm) |

A run's score is: trays complete out of trays that passed the exit line, order violations seen, and parts found on the floor.
The rule is `cell/score.py`. `scripts/line.py` applies it and prints one line per tray and a summary.

![A complete tray at the exit, as the packed camera sees it](docs/img/complete_tray.jpg)

![An arm holding a part over its pocket](docs/img/seating.jpg)

## What is in the scene

| Thing | Details |
|---|---|
| Infeed belt | 3.8 m long, 0.28 m wide, top at 0.85 m, 0.40 m/s towards +x |
| Tray belt | 3.2 m long, 0.20 m wide between guide rails, top at 0.78 m, 0.03 m/s towards -x |
| Part | 60 x 40 x 16 mm, 45 g, one 12 mm corner cut off; a label and a stripe on top (8 variants). Built never to sleep in the physics engine (`sleepThreshold` 0 in `cell/usd.py`): a part that has fallen asleep in a vacuum tool stays hanging in mid-air when the tool lets go. Do not remove that setting |
| Tray | 320 x 130 x 22 mm, 180 g, 8 pockets 12 mm deep with 0.75 mm clearance a side, a 4 mm lead-in bevel, a corner key in each pocket, finger recesses beside each pocket, a white mark on the leading end |
| Arms | `arm-upstream`, `arm-downstream`: the module's built-in `ur5e`, hung upside down from the beam at x = -0.45 and +0.45 m, y = -0.45 m, base 1.40 m above the floor |
| Vacuum tools | `vacuum-upstream`, `vacuum-downstream`: one cup, tool point 105 mm from the flange, reach 4 mm. The hold is on or off; there is no vacuum level |
| Cameras | `infeed-camera`, `tray-camera`, `packed-camera`: 1920 x 1200, looking straight down from 0.90 m, 45 degrees across (an 8 mm lens on a 2.3 MP sensor). `overview-camera` and `close-camera` for views of the cell |
| Photo-eyes | `infeed-eye`, `tray-eye`, `packed-eye`: a beam across the belt under each overhead camera; each counts the items that pass |
| Return bin | under the end of the infeed belt |

Axes: x along the belts, z up, the origin on the floor under the middle of the cell. Dimensions are in `cell/layout.py`.
Parts and trays that are not in play wait on the floor behind the back wall.

![Trays on the tray belt](docs/img/tray_still.jpg)

## Run it

You need a Viam account, the [`viam` CLI](https://docs.viam.com/dev/tools/cli/) logged in, and Python 3.10 or newer.

1. Create a machine in the Viam app. Make a key for the scripts and set up Python:

   ```sh
   viam machines api-key create --machine-id <machine id> --name scripts
   export VIAM_API_KEY_ID=<key id> VIAM_API_KEY=<key value>
   python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
   ```

2. Give the machine its config, `machine.json`. Either paste it in the app (CONFIGURE, JSON mode, save), or:

   ```sh
   .venv/bin/python scripts/set_config.py --machine-id <machine id>
   ```

   The script prints an `export VIAM_ADDRESS=...` line for the next steps; run it. (The address is also on the machine's CONNECT tab.)
3. Start the simulation from the machine's page. The first start takes a few minutes; later starts about one.
4. Run the line. It feeds parts and trays, takes back what leaves the belts, and judges every tray at the exit line:

   ```sh
   .venv/bin/python scripts/line.py --minutes 5
   ```

5. Optional, in a second terminal with the same exports: save a picture from each station's camera whenever its photo-eye counts an item:

   ```sh
   .venv/bin/python scripts/stills.py out/stills --minutes 5
   ```

Stop the simulation from the machine's page when you are done. The sandbox bills by the minute, and stops by itself after 60 minutes in which no arm has moved.

`CLAUDE.md` has the same steps written for a Claude session, with the checks to make after each one.

### What moves by itself

The belts run from the moment the simulation starts; their speeds are fixed in the scene file. A belt's surface does not look as if it moves: you see its motion in what it carries.
Parts and trays arrive only while `scripts/line.py` is running. The module has no feeder for custom parts yet, so the script sets each part and tray on its belt at rest and the belt takes it up.

![Parts and trays arriving](docs/gif/feeding.gif)

Parts ride the infeed belt (front) while trays ride the tray belt the other way (behind). The parts lying in one tray were set there by the test helper.

![The infeed camera's view](docs/gif/infeed.gif)

### Seeing the end state without packing anything

`scripts/set_tray.py` sets parts straight into the pockets of a tray that is riding the belt, so you can see a complete tray and watch the score line for it:

```sh
.venv/bin/python scripts/line.py --minutes 4 --reserve 24 &
sleep 60; .venv/bin/python scripts/set_tray.py t1 --mode good --first 72     # also: --mode turned, --mode gap
```

## Things to know before you write your program

- **One command per loop.** The world component answers about one command per simulation loop, 15 a second with this config. Reading many part poses one after another is slow, and competes with everything else you ask the world. `scripts/line.py` keeps to a few reads a second for that reason.
- **Poses are read one at a time and carry no time stamp.** The seating rule above was written so that it does not need a tray and a part read at the same instant.
- **Measure the part in the tool.** After a pick, read where the part sits relative to the tool (offset and yaw) and correct the release for it. In the test, 13 of 20 releases seated without the yaw correction and 20 of 20 with it.
- **Open first, read afterwards.** Three pose reads take a quarter of a second, in which a tray rides 8 mm on.
- **The vacuum cup has a body.** Driven onto a part's top face it pushes the part away. Stop the tool point a couple of millimetres above the part; the cup reaches 4 mm.
- **Do not move something a tool is holding.** `set_prop_pose` releases the part first.
- **Rendering runs at 15 Hz** (physics at 120 Hz), because the cameras are what costs time: with a picture per item the simulation ran at 0.89 of real time at 30 Hz (in a run that also carried a heavier line script) and 0.99 at 15 Hz. With a full-resolution picture taken of every item the simulation ran at 0.96 of real time on average, 0.75 in its slowest 10 seconds, and 1.00 between pictures. A camera that is being read renders every frame, and pauses half a second after its last read, so take pictures when you need them and not in a loop.

## Measured in the sandbox

Module `viam-labs:isaac-sim` 0.0.8, Isaac Sim 5.0.0, 2026-12-28. Details and the full tables are in `docs/sandbox-test.md`.
The belt, keyed-fit and arm rows were measured on a trial build of the scene (the same belts, parts, trays and arms, with a test belt and test tables added, rendering at 30 Hz); the other rows on the scene as published. The vacuum-tool row was driven by a test program that is not in this repository.

| Check | Result |
|---|---|
| Belt speeds, before and after a world reset | 0.40 and 0.03 m/s, within about 0.3 % |
| Feed for 5 minutes at full rate | 255 parts and 23 trays fed; none lost, none stacked, 0 on the floor (243 parts back in the bin, 12 still riding at the end) |
| Keyed fit: parts let go 3 mm above a pocket, up to 1.5 mm and 2 degrees off | right way 96 of 96 seated; wrong ways 48 of 48 not seated |
| Arms hanging from the beam | no drift in 60 s; reach commanded joints to 0.001 degrees |
| Vacuum tool, each arm: pick a part off a moving tray, hold it (half of them for 3.5 s), let it go 3 mm above a pocket of the moving tray | 10 of 10 picked, held and seated, on both arms |
| Scoring a tray set by hand: complete / one part turned / one pocket skipped | judged complete / incomplete / incomplete and out of order |
| Real-time factor, full feed, a full-resolution picture per item | 0.96 mean, 0.75 lowest 10 s sample |

## Limits

- The vacuum hold is on or off: no vacuum level, no leaks, no hold force that depends on the seal.
- Cameras are ideal pinhole cameras: no lens distortion, sensor noise or motion blur.
- There are no belt encoders. The belts run at the fixed speeds above; they cannot be stopped or re-timed while the simulation runs.
- Parts never arrive upside down or touching.
- The order rule is checked on one tray per second in turn and at the exit line. An out-of-order state that is put right within a few seconds can go unseen.
- Parts and trays are fed by a script, not by the machine config (see above).

## Change the scene

Everything under `assets/` is written by code in this repository:

```sh
.venv/bin/pip install -r requirements-build.txt
.venv/bin/python scripts/build_assets.py           # the USD files, from cell/layout.py and cell/usd.py
.venv/bin/python scripts/make_textures.py assets/tex
.venv/bin/python -m pytest tests                    # geometry, self-contained files, the seating rule
```

To run your changed scene, upload `assets/` to your own organization and point the config at it:

```sh
.venv/bin/python scripts/upload_assets.py --org-id <your org id> --version 0.0.1
```

It prints the path of a `machine.json` that uses your copy.

## Files

| Path | What |
|---|---|
| `machine.json` | the machine config |
| `assets/` | the scene: `cell.usda`, `tray.usda`, `part_0.usda` to `part_7.usda`, textures |
| `cell/layout.py`, `cell/usd.py`, `cell/pool.py` | dimensions, the code that writes the scene files, the pool of parts and trays |
| `cell/score.py` | the seating and order rule |
| `scripts/set_config.py` | write `machine.json` to a machine |
| `scripts/line.py`, `scripts/stills.py`, `scripts/set_tray.py` | feed and score the line; triggered pictures; set a tray by hand |
| `scripts/trials/` | the scripts behind `docs/sandbox-test.md`; some need the trial scene (`build_assets.py --trial`, `build_config.py --trial`) |
| `scripts/build_assets.py`, `scripts/make_textures.py`, `scripts/build_config.py`, `scripts/upload_assets.py` | rebuild the scene and the config |
| `tests/` | checks that need no simulator |
| `docs/sandbox-test.md`, `docs/licences.md` | what was tested and how; where each asset comes from |

## Licence

Apache 2.0. The arm model and the material definition are not in this repository and keep their own terms; see `NOTICE` and `docs/licences.md`.
