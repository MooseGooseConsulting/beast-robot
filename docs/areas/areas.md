# Areas

For now, the doc for each part of the robot (`AGENTS.md` rule 2) is its area doc here. Each one records what its area allows, what it removed and why.

## Build-up plan

This is the plan we are carrying out now: put stock code on the robot for every area, then change it one decision at a time and write each change down. Stock means plain, unmodified upstream code. This is a plan and not a standing rule, which is why it is here and not in `AGENTS.md`. It stops applying to an area once that area is closed, and it is deleted when every area is closed.

### Step 1. Lay down stock

- **Pick.** For each area, the stock pick is the newest version, on the day of the pick, that runs on this robot's platform: the Ubuntu 24.04 arm64 that the allowed JetPack ships. For ROS packages that is the version in NVIDIA's Isaac ROS apt repo; for code with no package, the newest release that builds on that platform.
- **What counts as stock.** A Lyrical package, the device maker's own driver, firmware or SDK, or an established single-purpose open-source package. Waveshare's ESP32 firmware is the device maker's; Waveshare's ROS code (`ugv_ws`) is not stock.
- **Record it once.** The area doc's Stock section names the pick, its version and a link. It is the reference the area is compared against and is not updated when newer releases appear.
- **Install it all together.** For the areas picked on 2026-12-21, Allowed starts as the stock pick installed and not wired up (the initial stock pack), unless the area doc records a different decision.

### Step 2. Change it one decision at a time

- Go area by area and ask what this robot needs that stock does not do.
- Each change is one decision, raised as a decision point in the PR: a setting, a patch, a source build, an extra node, a different version, or something removed.
- Each change is written in the area doc, under Departures from stock or Removed, with its reason next to it in a line or two.
- A reason is one of:
  - **Vendor source:** a line in the vendor's code, linked.
  - **Hardware fact:** with its source. A measurement taken on this robot counts; its record is the source.
  - **Recorded problem:** seen on this robot, with where and when.
  - **Wiring:** the stack does not start or connect without it (a device path, a topic remap, a frame name).
  - **Capability:** the owner's recorded decision that the robot does something (for example "maps in 3D"). A capability decision allows a package or a feature; it never justifies a number.
- Any other reason ("best practice", "to be safe", "chosen without a test") does not count, and that part stays stock.
- Before writing anything of our own, `AGENTS.md` rule 1 applies.
- Measurements and recorded problems from the earlier `beast-lyrical` repository count only when re-recorded here with their original source. No code is copied from it.

### Step 3. Close the area

- The area doc now says what is stock, what we changed and why, and what we removed and why.
- The plan no longer applies to that area. Nobody resets it to stock. It changes only by new decisions under `AGENTS.md`.

### Still to build: the allowed list and the sweep

Nothing below exists yet.

One file, the robot manifest, lists everything allowed on the robot. Each entry links to the area doc that holds its reason. Its path is not yet chosen. It is not the build manifest: the per-build record `docs/build/build.md` rule 7 describes, which lists what one build consumed and produced.

- **Baseline:** the JetPack image area 1 allows (its package list).
- **Software:** what the release and the host setup install on top.
- **Data locations:** each with a label, what writes it, why it is kept, for how long, and whether it is backed up (recordings, maps, calibration, logs).
- **OS state:** each item named (SSH host keys, Wi-Fi and Tailscale state).

The sweep deletes unlisted software. Unlisted data stops the deploy and is reported until a PR lists it or allows its deletion. A new data location exists only once a PR adds it to the manifest.

## Areas

- [01 OS and host](01-os-and-host.md)
- [02 ROS install](02-ros-install.md)
- [03 Motor board](03-motor-board.md)
- [04 Command path](04-command-path.md)
- [05 Lidars](05-lidars.md)
- [06 Cameras](06-cameras.md)
- [07 Odometry and localization](07-odometry-and-localization.md)
- [08 Mapping](08-mapping.md)
- [09 Navigation](09-navigation.md)
- [10 Robot model](10-robot-model.md)
- [11 Power and standby](11-power-and-standby.md)
- [12 Screen, sounds, and lights](12-screen-sounds-lights.md)
- [13 Recording, metrics, and backup](13-recording-metrics-backup.md)
- [14 Remote operation](14-remote-operation.md)
- [15 Operator CLI](15-operator-cli.md)
- [16 Deploy and checks](16-deploy-and-checks.md)
