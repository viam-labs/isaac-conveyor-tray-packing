# Conveyor tray packing: notes for a Claude session

This repository is a simulated packing cell for the Viam simulation sandbox (`viam-labs:isaac-sim` module). It holds the scene, the machine config
and the scripts that feed and score the line. It does not hold a program that packs.

## The task

Parts arrive on the infeed belt (0.40 m/s, about 52 a minute, random spacing, position across the belt and yaw, top side up). Empty trays arrive on
the tray belt (0.03 m/s, one every 13.3 s, running the other way). Each tray has 2 x 4 pockets. A part is a 60 x 40 x 16 mm housing with one corner
cut off, and it fits a pocket one way only (each pocket has a key in one corner). Pack the parts into the trays, filling the pockets of each tray in
order 1 to 8: from the tray's leading end, column by column, and in each column the pocket farther from the infeed belt first. Parts that are not
picked ride into the return bin at the end of the infeed belt; that is allowed.

A tray is judged when its centre passes x = -1.00 m. It is complete when all 8 pockets hold a seated part: underside within 0.6 mm of the pocket
floor, tilt under 2.5 degrees, turned like the tray within 3 degrees, within 1.2 mm of the pocket centre across the tray. The rule is `cell/score.py`;
`scripts/line.py` applies it. Score of a run: trays complete of trays out, order violations seen, parts found on the floor.

The cell has two arms hanging from a gantry beam (`arm-upstream`, `arm-downstream`), each with a vacuum tool (`vacuum-upstream`,
`vacuum-downstream`), three overhead cameras (`infeed-camera`, `tray-camera`, `packed-camera`), an `overview-camera`, and three photo-eyes
(`infeed-eye`, `tray-eye`, `packed-eye`). Dimensions are in `cell/layout.py`; x runs along the belts, z is up.

## Set the cell up in the sandbox

Use the Viam MCP tools if you have them (`list_machines`, `create_machine`, `start_simulation`, `read_simulation`, `read_machine_status`,
`read_machine_logs`, `run_docommand`, `stop_simulation`); the Viam app's buttons do the same. Shell commands below assume `python3` and the `viam` CLI, logged in.

1. **Check nothing else is running.** An organization may be limited to one simulation at a time. `list_machines` for the organization, then
   `read_simulation` for any machine that was online recently. Do not stop a simulation you did not start; wait for it.
2. **Create a machine** in the user's organization and location (ask which if it is not given). Note its machine id.
3. **Make a key for the scripts and set up Python.** The key's value is printed once; keep it out of the repository and out of your reports.

   ```sh
   viam machines api-key create --machine-id <machine id> --name scripts     # prints Key ID and Key Value
   export VIAM_API_KEY_ID=<key id> VIAM_API_KEY=<key value>
   python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
   ```

4. **Set the machine's config** to `machine.json`, whole. The file is about 28 KB (it lists 96 parts and 10 trays), so use the script instead of typing it into a tool call:

   ```sh
   .venv/bin/python scripts/set_config.py --machine-id <machine id>
   ```

   It prints an `export VIAM_ADDRESS=...` line; run that line. The config downloads the scene files by itself; nothing has to be uploaded.
   (By hand: the machine's CONFIGURE tab, JSON mode, paste, save. The address is on the CONNECT tab.)
5. **Start the simulation** and wait. `read_simulation` goes from `provisioning` to `started`; the first start of a machine can take several minutes.
6. **Check the resources.** `read_machine_status` must list all of these as `ready`: `sim-world`, `arm-upstream`, `arm-downstream`,
   `vacuum-upstream`, `vacuum-downstream`, `infeed-camera`, `tray-camera`, `packed-camera`, `overview-camera`, `close-camera`, `infeed-eye`,
   `tray-eye`, `packed-eye`. They come up one after another over about a minute.
   - If `read_machine_logs` (filter `StreamTerminatedError`) shows that error, or resources stay unready after five minutes, stop the simulation
     and start it again. That start-up fault of module 0.0.8 clears on a restart.
7. **Check the world answers:** `run_docommand` on `sim-world` with `{"command": "status"}` returns `"playing": true` and a `perf` block.
   `real_time_factor` should be close to 1.
8. **Run the line** for three minutes:

   ```sh
   .venv/bin/python scripts/line.py --minutes 3
   ```

   Expect about 52 parts and 4.5 trays fed a minute, a `TRAY` line for each tray that passes the exit line (empty trays are reported
   `"complete": false`), and a `RESULT` line at the end with `real_time_factor` near 1 and no "no free part" or "no free tray" counts.
9. **Check a picture.** Start the line again in the background, and save triggered pictures beside it:

   ```sh
   .venv/bin/python scripts/line.py --minutes 2 > out_line.log 2>&1 &
   .venv/bin/python scripts/stills.py out/stills --minutes 1
   ```

   Look at one of the `out/stills/infeed_*.jpg` files (the script keeps the newest 30 per station and reuses the numbers): the green belt with
   one or more light grey parts, each with a cut corner, a label and an orange stripe. The first camera read after a start may fail with
   "no frame available yet"; the next one works.
10. **Check the end state can be reached** (optional). Wait for step 9's line to end, then:

    ```sh
    .venv/bin/python scripts/line.py --minutes 4 --reserve 24 > out_line.log 2>&1 &
    sleep 60; .venv/bin/python scripts/set_tray.py t1 --mode good --first 72
    ```

    `set_tray.py` reports the pockets it seated (it retries; 8 of 8 is the aim). When that tray reaches the exit, `out_line.log` has a `TRAY` line
    for `t1` with `"complete": true`. (Later lines for `t1` are the same tray fed again, empty.)
11. **Stop the simulation** when the work is done, and check with `read_simulation` that it stopped. It is billed by the minute.

## Things that will trip you up

- The world answers about one command per simulation loop (15 a second here). Do not poll many poses in a loop; do not send bursts and expect them to run in parallel.
- `get_prop_pose` reads one prop and has no time stamp. A tray moves 0.03 m/s and a part on the infeed belt 0.40 m/s between two reads.
- `set_prop_pose` releases a part from a vacuum tool before it moves it. Never move a part that a tool may be holding.
- The vacuum cup has a collision body. Stop the tool point about 2 mm above a part's top face (the cup reaches 4 mm); driven onto the part it pushes the part away.
- With the Viam Python SDK, import every component class you will use (`Arm`, `Gripper`, `Camera`, `Sensor`, `Generic`) before `RobotClient` connects.
- A camera renders every frame while it is being read and for half a second after. Read cameras when needed, not continuously, or the simulation falls below real time.
- Changing the world's attributes or its props needs the simulation stopped and started. A world `reset` puts every part and tray back to its waiting place and the arms to their start pose.
- The arms start with the tool pointing down over the gap between the belts: joints `[72.77, 64.0, -132.49, -21.51, 90.0, 17.23]` degrees.

## Working on the repository

- `.venv/bin/pip install -r requirements-build.txt && .venv/bin/python -m pytest tests` needs no simulator.
- The scene files under `assets/` are generated: change `cell/layout.py` or `cell/usd.py`, run `scripts/build_assets.py` and `scripts/make_textures.py assets/tex`, and upload with
  `scripts/upload_assets.py --org-id <org> --version <new version>` to run the changed scene from your own organization.
- Keep the README, this file and `docs/sandbox-test.md` in step with what was measured. Do not state a number that was not measured.
- Do not commit API keys, machine addresses, organization ids other than the public asset organization in `machine.json`, or anything under `out/`.
