# beast-robot — agent rules

ROS 2 Lyrical stack for a Waveshare UGV Beast (Jetson Orin Nano), built up from stock. Before working in an area, read its doc in `docs/areas/`. Before building, read `docs/build/build.md`.

## 1. Challenge every addition

- Before adding anything of our own (a node, script, package, setting, check or wrapper), look for what already does the job:
  - something already in this repo or on the robot: use it or extend it;
  - something upstream (the ROS package, the vendor driver, a newer release): take that.
- We write our own only when neither does the job, and the owner decides that. Say what you looked at and why it didn't fit.
- What we do add is the smallest thing that does the job. No extra checks, fallbacks or safeguards ride along with it.

## 2. Decisions live in the area docs

Each area doc (`docs/areas/NN-*.md`) records what its area allows and what it has removed, each with its reason (for example "no e-stop: the reason other robots have one doesn't apply here"). Read an area's doc before working in it. Re-adding something listed as removed takes a new reason, in a PR that changes the doc.

## 3. Stock first; every departure has a reason

Stock is the reference each area is compared against, recorded once in its area doc's Stock section; how it is chosen is in `docs/areas/areas.md` ("Setting up an area"). A departure is any setting, patch, source build, extra node or layer that differs from stock. Its reason sits next to it and is one of:

- **Vendor source:** a line in the vendor's code, linked.
- **Hardware fact:** with its source. A measurement taken on this robot counts; its record is the source.
- **Recorded problem:** seen on this robot, with where and when.
- **Wiring:** the stack does not start or connect without it (a device path, a topic remap, a frame name).
- **Capability:** the owner's recorded decision that the robot does something (for example "maps in 3D"). A capability decision allows a package or a feature; it never justifies a number.

Any other reason ("best practice", "to be safe", "chosen without a test") does not count, and the departure is removed.

Versions are separate from departures. The version installed or pinned is the one the area doc's Stock section names and its Allowed section allows (for source dependencies, as pinned in `robot/sources.repos`). A version moves, up or down, only by a recorded decision that names a fix or feature this robot uses, from the release notes. Stock being newer is not a reason to move.

## 4. Our own numbers

Every limit, timeout, rate or threshold in our own code needs a reason from rule 3. Without one, the mechanism goes, or the number is measured on the robot before merge and that measurement becomes its reason. Safety numbers follow the same rule.

## 5. The robot manifest

One file, the robot manifest, lists everything allowed on the robot. Each entry links to the area doc that holds its reason. Its path is not yet chosen. It is not the build manifest: the per-build record `docs/build/build.md` rule 7 describes, which lists what one build consumed and produced.

- **Baseline:** the JetPack image area 1 allows (its package list).
- **Software:** what the release and the host setup install on top.
- **Data locations:** each with a label, what writes it, why it is kept, for how long, and whether it is backed up (recordings, maps, calibration, logs).
- **OS state:** each item named (SSH host keys, Wi-Fi and Tailscale state).

The sweep deletes unlisted software. Unlisted data stops the deploy and is reported until a PR lists it or allows its deletion. A new data location exists only once a PR adds it to the manifest.

## 6. What goes where

| Kind | Home |
| --- | --- |
| Code and configuration | This repo |
| Secrets | Doppler, written to the robot at deploy |
| Bulk data and binaries (recordings, maps, CAD, photos) | Garage |

Each kind has one home, its source of truth. Copies elsewhere, such as a recording on the robot before its backup or a secret written to the robot, are caches. This repo is public: secrets, IP addresses and house data live in their homes above.

## 7. One owner per exclusive device

Exactly one process opens each exclusive device: the motor board's serial port, the OAK-D Lite, each lidar. Everything else gets that device's data over ROS topics. Ownership needs no extra node or arbitration.

## 8. One publisher per TF edge

In anything that runs together, one node publishes `odom → base_footprint` and one publishes `map → odom`. A conflict is fixed by switching a publisher off.

## 9. When unsure, stop and ask

When a rule, a decision or a fact is unclear, say so in the PR or ask the owner. Fill a gap only with what an area doc, a vendor source or a measurement supports, never with a guess, a new layer, or something copied from another codebase or another robot.

## 10. Tests

A bug fix comes with a test that fails without the fix. When the bug reproduces only on the robot, the PR says so and records how it was checked there. A test that exists only to satisfy this rule does not count.

## 11. Docs

Only the root has a `README.md`; every other doc is named for what it describes. Docs state what is, not a narrative of what happened. Dates that are facts, such as versions, build dates and when a measurement was taken, belong.

## 12. Precedence

1. Challenging an addition (rule 1) comes before adding it.
2. A recorded decision beats an agent's judgement.
3. A sourced fact beats a stock default.
4. When a sourced fact contradicts a recorded decision, stop and ask (rule 9); the decision is re-made in a PR.
