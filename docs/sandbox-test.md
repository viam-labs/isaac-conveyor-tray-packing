# Sandbox test notes

Module `viam-labs:isaac-sim` 0.0.8. The sandbox ran Isaac Sim 5.0.0 with CPU physics (`ccd_enabled=True`, `updateToUsd=True`), physics at 120 Hz, `real_time` on. Rendering ran at 30 Hz in the first two sessions and the first run of the third, and at 15 Hz from then on.
Pose reads from the test workstation took 130 to 170 ms each, so speeds are given with the bounds that timing allows.
The trials that move an arm (T4 and the staged pictures) were driven by a test program that is not part of this repository; the others use the scripts in `scripts/` and `scripts/trials/`.

## 2026-12-28: belts (T1) and feed (T2)

**T1 belts: pass.** The belts are fixed boxes whose surface velocity is set in `assets/cell.usda`; parts and trays are `usd` props.

| Check | Wanted | Measured | After a world `reset` |
|---|---|---|---|
| Part on the infeed belt, over 3.05 m | 0.400 m/s | 0.3993 (bounds 0.392 to 0.407) | 0.4010 |
| Tray on the tray belt, over 0.30 m | 0.0300 m/s | 0.0301 (0.0296 to 0.0305) | 0.0301 |
| Part on a 0.75 m/s test belt, over 3.1 m | 0.750 m/s | 0.7508 (0.727 to 0.775) | 0.7512 |
| Part left still for 30 s, then set on the infeed belt | moves at once | 0.4011 m/s | |
| Sideways drift, tilt | none | 0.02 mm, 0.0 deg | same |
| Photo-eyes | count each item | infeed eyes counted every part, tray eye every tray | same |

A jointed test item (three slabs, two hinges) loaded, but its pose cannot be read through the world's commands (the read returns the root, which does not follow the links), so this run does not show whether it rode the belt.

**T2 feed: pass after two changes.** 96 parts and 10 trays, fed by `scripts/line.py` at 52 parts a minute and one tray per 13.3 s, nothing picked.

| Run | Parts fed | Trays fed | Taken back from the bin | Found on the floor | Trays out | Real-time factor |
|---|---|---|---|---|---|---|
| 5 min, world-state publishing on | 252 (schedule 260) | 23 | 234 | 9 | 16 | 0.91 |
| 4 min, publishing off | 197 (schedule 208) | 18 | 176 | 7 | 12 | 0.9985 |

- No shortage of free parts or trays; nothing stacked or thrown; a part or tray moved by `set_prop_pose` starts at rest.
- Publishing 107 prop poses to a world state store cost about 9 % of real time, so the config leaves it off.
- The parts "on the floor" had fallen through the return bin's 20 mm floor. The bin floor is now 120 mm thick; to be re-checked in the next run.
- Three pose reads issued together took 0.13 s.
- Physics took 18 ms of each 33 ms loop in the second run.

## 2026-12-28, second session: jointed item, arms (T3), keyed fit (T6), scoring (T7, part), cameras (T5, part)

Config: the world, 96 parts, 10 trays, 4 photo-eyes, 5 cameras, both arms with their vacuum tools (14 components). Four boots, about 40 s each to "world ready"; no start-up fault seen.

**Jointed item on a belt.** A three-slab, two-hinge item that starts on the 0.75 m/s test belt rides it with all three slabs together, keeping pace with a rigid part beside it, after each of two world resets (pictures). `set_prop_pose` does not move a jointed prop, and `get_prop_pose` does not follow its links.

**T3 arms: pass.** Two built-in `ur5e` hung from the beam, base turned half a turn about x.

| Check | Wanted | Measured |
|---|---|---|
| Hold the start pose for 60 s | under 0.5 deg drift | 0.000 deg, both arms |
| Move every joint by 10 to 30 deg | under 1 deg error at the end | 0.001 deg, in 0.4 to 0.5 s of sim time |
| Reported end position against UR5e kinematics for the same joints | within 2 mm | within 0.1 mm (three poses) |
| Real-time factor with arms, tools and cameras configured, cameras unread | | 1.00 (physics and render 15 to 17 ms of each 33 ms loop) |

Found on the way: with the start pose `[90, -70, -110, -90, 90, 0]` an arm's elbow hangs 0.84 m above the floor; a test table put under it pushed the arm off its start pose. The cell itself has nothing there.

**T6 keyed fit: pass.** Parts let go 3 mm above the pockets of a tray standing on a still table.

| Drops | Wanted | Result |
|---|---|---|
| Right way, up to 1.5 mm and 2 deg off, 96 drops | all seated | 96 of 96. Height above the pocket floor -0.01 to +0.15 mm, tilt up to 1.3 deg, yaw error up to 1.3 deg, up to 0.82 mm across and 0.76 mm along |
| Half a turn (16), quarter turns (16), flipped at all four yaws (16) | none seated | 48 of 48 not seated: half a turn lies tilted about 12 deg, quarter turns lie 12 mm high, flipped parts lie upside down on top |

So the rule's tolerances (0.6 mm height, 2.5 deg tilt, 3 deg yaw, 1.2 mm across) hold in the sandbox's physics.

**T7 scoring on a moving tray: two of three cases shown.** `scripts/set_tray.py` set parts into trays riding the tray belt while `scripts/line.py` ran.

| Tray | Judged at the exit line |
|---|---|
| All 8 parts set the right way | complete, pockets 1 to 8 seated |
| Pocket 5's part half a turn round | not complete: pocket 5 not seated (height, tilt, yaw) |
| Pocket 2 left empty | not shown: the helper took 1.2 s and its parts missed the pockets |

The tray travelled 12 to 27 mm between the two tray reads that bracket the part reads; the rule allows for that travel.
Open: the order check between exits (the sweep) gave changing answers for the complete tray and is not yet trustworthy.

**T5 cameras: pictures right, cost high.** Intrinsics at 1920 x 1200: focal length 2317.6 px, centre (960, 600). Image x runs along the belts, towards the infeed belt is up. The tray index mark appears where its pose puts it (637 px against 637.5 px predicted, at 960 x 600, world paused). Textures and labels load from the asset package.

| Three overhead cameras | Real-time factor |
|---|---|
| configured, not read (they pause after 2 s) | 0.94 to 1.00 with the line script feeding |
| 1920 x 1200, each read once a second | 0.39 |
| 960 x 600, each read once a second | 0.69 |

A camera that is being read renders every frame (30 a second here), so three cameras read at 1 Hz are never paused. Still to measure: rendering at 15 Hz, `render_quality: "performance"`, and reads far enough apart for cameras to pause.
Photo-eye counts during these runs: infeed eye 141 parts, tray eye 13 trays, packed eye 8 trays.

## 2026-12-28, third session: vacuum tools (T4), camera cost (T5), scoring (T7)

**What limits a client.** The world answered about one command per simulation loop: 30 a second with rendering at 30 Hz, 15 a second at 15 Hz. Commands sent together are not answered faster. `scripts/line.py` was cut down to a few reads a second because of this (it had been using 26 a second, which also slowed every other caller).

**T5 camera cost: pass with triggered stills.** Five minutes at full feed (52 parts a minute, a tray every 13.3 s), `scripts/stills.py` saving one 1920 x 1200 picture from a station's camera each time its photo-eye counts an item, `camera_idle_sec` 0.5.

| Rendering | Real-time factor, mean (lowest 10 s sample) | Pictures taken of items counted | Time per picture |
|---|---|---|---|
| 30 Hz | 0.89 (0.71), with the old line script's heavy polling | infeed 190 of 201, tray 20 of 20, packed 14 of 15 | 0.36 s median |
| 15 Hz | 0.99 (0.93) | infeed 240 of 245, tray 22 of 22, packed 17 of 17 | 0.32 s median |

For comparison, reading every camera once a second without pausing gave 0.39 at 1920 x 1200 and 0.69 at 960 x 600 (second session).
A triggered infeed picture shows each part's cut corner, label and stripe (`docs/img/infeed_still.jpg` is a later one of the same kind): which way round a part lies can be read from it. Two parts less than a poll interval apart share one picture, which is why a few counts have no picture of their own.
Not measured: `render_quality: "performance"`, and 30 Hz rendering with the lighter line script.

**T7 scoring: all three cases shown.** With the rewritten line script (rule in `cell/score.py`, tested offline in `tests/test_score.py`):

| Hand-set tray | Judged at the exit line | Order check before the exit |
|---|---|---|
| All 8 seated (first run of this session) | complete, in order | no violation reported |
| Pocket 5's part half a turn round (second session) | not complete: pocket 5 not seated | |
| Pocket 2 left empty, the rest seated | not complete, out of order: pockets 1, 3 to 8 | reported 14 times while the tray rode to the exit |

The helper that sets parts into a moving tray misses when the world is busy (its parts land on the ribs); it retries, and a tray it could not finish is judged for what it holds.
At 15 Hz rendering the tray travelled 18 mm (median) between the two tray reads of a check; 3 of 36 checks exceeded the 30 mm limit and were skipped, as designed.

**T4 vacuum tools: pass on the upstream arm, half on the downstream arm.** `suction_backend: "weld"`, cup 12 mm radius, tool point 105 mm from the flange, reach 4 mm. The cup has a collision body: driven onto a part's top face it pushes the part aside (20 to 30 mm in the first attempts), so the cup must stop short of the part; these runs stop 2 mm above it.

| Per arm, 10 cycles | Upstream | Downstream |
|---|---|---|
| Part picked from a still table | 10 | 10 |
| Still held after a full-speed move (180 deg/s limit) | 10 | 10 |
| Part in the tool where it was picked (offset, yaw) | 0.0 mm, 0.0 deg | 0.0 mm, 0.0 deg |
| Let go 3 mm above a pocket: seated | 10 | 5 |
| Taken back out of the tray: the tool took the part, not the tray | 10 | 5 (the 5 that had seated) |

The downstream arm's five misses landed 3 to 18 mm along the tray and tilted on a rib. Cause not found yet; to be looked at with the tool's reported position at the moment of release.
With the default `native` backend the same trial held and carried 19 of 20; its releases were not judged because the cup was still pushing the part in those runs.

**Jointed item:** picture in `docs/img/trial_jointed_item.jpg` (three frames 1 s apart after a reset; the belt carries things to the left in this view).

## 2026-12-28, fourth session: vacuum release, final config, pictures

**T4 vacuum tools: pass, with two things the program driving the arms must do.** Weld backend, 10 cycles on each arm in every run.

| Check | Upstream arm | Downstream arm |
|---|---|---|
| Part picked from a still table, cup stopped 2 mm above it | 10 of 10 (three runs) | 10 of 10 (three runs) |
| Still held after a full-speed move | 10 of 10 | 10 of 10 |
| Tool and part at the commanded release point (reported end position, part pose) | 0.0 mm, 0.0 deg, all 10 | 0.0 mm, 0.0 deg, all 10 |
| Part taken back out of a tray: the tool took the part, not the tray | 10 of 10 (run 3 of the third session) | 5 of 5 seated parts |
| Let go 3 mm above a pocket of a tray lying loose on a table: seated | 10 of 10 in one run, 0 of 10 in two | 5 of 10 in one run, 0 of 10 in two |

The misses in the last row were traced to the test, not the tool:
1. **The loose tray had moved.** At the moment of release the tray was 3 to 29 mm from where it had been set, while tool and part were exactly on target. A tray lying loose on a table is nudged by a part passing 3 mm above it at the end of a fast descent. In the cell the tray rides between guide rails.
2. **A part held still falls asleep.** With the first asset build, a part that hung in the tool for 2 s or more stayed in mid-air when the tool opened (0 of 3 dropped after a dwell of 2 to 5 s; 3 of 3 dropped when let go at once). The parts are now built so that they never sleep; after that a part let go following a dwell of several seconds dropped.

**Final config** (`machine.json`: no test tables or test belt; parts that never sleep; rendering 15 Hz; `camera_idle_sec` 0.5), five minutes at full feed with a 1920 x 1200 picture per item:

| | |
|---|---|
| Parts fed / taken back by the bin / found on the floor | 255 / 243 / 0 (12 still riding at the end) |
| Trays fed / out | 23 / 16 |
| Pictures | infeed 237, tray 21, packed 17 |
| Real-time factor | 0.96 mean, 0.75 lowest 10 s sample; 1.00 between pictures |
| Physics and render per 66.7 ms loop | 36 ms (20 ms before the parts were kept awake) |

A six-minute run on the same config that also saved 90 frames for the GIFs averaged 0.94. In it a tray set by hand with 8 parts was judged complete at the exit line (`docs/img/complete_tray.jpg` is the packed camera's picture of it).
Pictures and GIFs in `docs/img` and `docs/gif` are from these runs. In `seating.jpg` the downstream arm has lifted the fourth part of a hand-set tray 18 mm clear of its pocket.

**T4 in the cell itself: pass.** Final config; an empty tray set on the tray belt, riding between its guide rails at 0.03 m/s; a part lying loose on top of the tray; each arm picks the part off the moving tray, holds it (every second cycle for 3.5 s), and lets it go 3 mm above a pocket of the same moving tray.

| Per arm, 10 cycles | Upstream | Downstream |
|---|---|---|
| Picked off the moving tray | 10 | 10 |
| Still held at the end of the hold | 10 | 10 |
| Seated in the pocket it was let go over | 10 | 10 |
| of which after a 3.5 s hold | 5 of 5 | 5 of 5 |

What it took to get there, all of it on the side of the program driving the arms, and worth knowing:
- The program has to measure where the part sits in the tool after the pick (offset and yaw) and correct the release for it. Without the yaw correction 13 of 20 seated.
- Reading poses between arriving over the pocket and opening the tool costs time (three reads took a quarter of a second, 8 mm of tray travel). Open at the planned instant and read afterwards.
- Do not lift a part out of a pocket of a moving tray with an arm that stands still: the pocket wall runs into the held part and the tray is pushed askew.
- Keep to the reach each arm has over the tray belt (about 0.25 m either side of its base along the belt); beyond it the arm ran into the cell and a move timed out.

## 2026-12-28: clean test

A fresh Claude session, given only this repository, brought the cell up on a new machine in a different organization from the one it was developed in, following `CLAUDE.md`.

| Step | Result |
|---|---|
| Machine created, config set, simulation started | all 13 resources ready; world ready about a minute after the start; no start-up fault in the logs |
| World status | playing, real-time factor 1.00 |
| `scripts/line.py --minutes 3` | 155 parts and 14 trays fed, 146 parts back in the bin, 7 trays out, no shortage; real-time factor 1.00 |
| `scripts/stills.py` for a minute beside the line | 47 infeed, 4 tray, 2 packed pictures; real-time factor 0.97 mean, 0.93 lowest; the infeed picture shows the belt and a part with its cut corner, label and stripe |
| `scripts/set_tray.py t1 --mode good` with the line running | 8 of 8 seated on the second attempt; the line judged `t1` complete at the exit |
| `pytest tests` | 10 passed |
| Scene files and textures rebuilt from the code | identical to the committed `assets/` |

The session ran the scene from a working copy of the asset file in that organization.
What it found unclear was fixed afterwards: `numpy` was missing from `requirements.txt`; the steps said `python` where the machine only had `python3`; setting a 28 KB config through a tool call is impractical (`scripts/set_config.py` was added, which also prints the address); how to check for other simulations, how to run the line and the stills together, and which picture file to look at were not spelled out.

## 2026-12-28: final check

From a clean export of this repository, with only `requirements.txt` installed, `scripts/set_config.py` wrote `machine.json` as committed to a new machine in the asset organization, and the cell was started from the published asset file (`conveyor-tray-packing-assets` 1.0.0, sha256 `a853afac...5265`; it differs from the clean test's copy only in the names of three camera-bracket prims).

| Check | Result |
|---|---|
| `scripts/line.py --minutes 3` | 155 parts and 14 trays fed, 146 parts back in the bin, 7 trays out; real-time factor 1.00 |
| `scripts/stills.py` for a minute beside it | 40 infeed, 4 tray, 4 packed pictures; real-time factor 0.97 mean, 0.94 lowest |

After the asset file was made public, a machine in a second organization was given the same `machine.json` and started: it downloaded the file and `scripts/line.py --minutes 2` fed 103 parts and 9 trays at a real-time factor of 1.00. So the config works from an organization that does not own the file.
