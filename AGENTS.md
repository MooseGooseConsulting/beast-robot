# beast-robot — agent rules

ROS 2 Lyrical stack for a Waveshare UGV Beast (Jetson Orin Nano), built up from stock. Before working in an area, read its doc in `docs/areas/`. Before building, read `docs/build/build.md`.

These rules are for whoever reviews a PR as much as for whoever writes it. A reviewer applies them to the diff.

## 1. Challenge every addition

- Before adding anything of our own (a node, script, package, setting, check or wrapper), look for what already does the job:
  - something already in this repo or on the robot: use it or extend it;
  - something upstream (the ROS package, the vendor driver, a newer release): take that.
- Looking means reading the code. Read how the package you are working with already does the thing: its source, its parameters and its own tools. That source is not in this checkout, because packages are installed from apt; each area doc links it, so read it there, at the version we install. Its README, a search result or what you remember is not enough. For example, RTAB-Map manages its own databases: read how before writing anything that manages them.
- We write our own only when neither does the job. That is a decision, so raise it as an explicit decision point in the PR: what we are adding, what you read (the file or link), and why it didn't fit. Do not write an ADR or any other decision file for it.
- What we do add is the smallest thing that does the job. No extra checks, fallbacks or safeguards ride along with it.

## 2. If it's written in the docs, it's decided. If it isn't, it's still open

- When we decide something, write it down right then, before moving on: what, the date and why, in a line or two. It goes in the doc for that part of the robot. If it replaces an earlier decision, replace that line.
- Before working on a part of the robot, read its doc and follow it. If you think a decision is wrong, say so. Don't work around it.
- Write only what was actually decided. Your own choice is not a decision: raise it as a decision point in the PR.
- No ADRs and no decision lists. A comment says why its own line is the way it is. Anything bigger goes in the docs.

## 3. Our own numbers

Every limit, timeout, rate or threshold in our own code needs a reason: a line in the vendor's code, a hardware fact with its source, or a problem seen on this robot. Without one, the mechanism goes, or the number is measured on the robot before merge and that measurement becomes its reason. Safety numbers follow the same rule.

## 4. The robot manifest

One file, the robot manifest, lists everything allowed on the robot. Each entry links to the area doc that holds its reason. Its path is not yet chosen. It is not the build manifest: the per-build record `docs/build/build.md` rule 7 describes, which lists what one build consumed and produced.

- **Baseline:** the JetPack image area 1 allows (its package list).
- **Software:** what the release and the host setup install on top.
- **Data locations:** each with a label, what writes it, why it is kept, for how long, and whether it is backed up (recordings, maps, calibration, logs).
- **OS state:** each item named (SSH host keys, Wi-Fi and Tailscale state).

The sweep deletes unlisted software. Unlisted data stops the deploy and is reported until a PR lists it or allows its deletion. A new data location exists only once a PR adds it to the manifest.

## 5. What goes where

| Kind | Home |
| --- | --- |
| Code and configuration | This repo |
| Secrets | Doppler, written to the robot at deploy |
| Bulk data and binaries (recordings, maps, CAD, photos) | Garage |

Each kind has one home, its source of truth. Copies elsewhere, such as a recording on the robot before its backup or a secret written to the robot, are caches. This repo is public: secrets, IP addresses and house data live in their homes above.

## 6. One owner per exclusive device

Exactly one process opens each exclusive device: the motor board's serial port, the OAK-D Lite, each lidar. Everything else gets that device's data over ROS topics. Ownership needs no extra node or arbitration.

## 7. One publisher per TF edge

In anything that runs together, one node publishes `odom → base_footprint` and one publishes `map → odom`. A conflict is fixed by switching a publisher off.

## 8. When unsure, stop and ask

When a rule, a decision or a fact is unclear, say so in the PR or ask the owner. Fill a gap only with what an area doc, a vendor source or a measurement supports, never with a guess, a new layer, or something copied from another codebase or another robot.

## 9. Tests

A bug fix comes with a test that fails without the fix. When the bug reproduces only on the robot, the PR says so and records how it was checked there. A test that exists only to satisfy this rule does not count.

## 10. Docs

Only the root has a `README.md`; every other doc is named for what it describes. Docs state what is, not a narrative of what happened. Dates that are facts, such as versions, build dates and when a measurement was taken, belong.

## 11. Precedence

1. Challenging an addition (rule 1) comes before adding it.
2. A recorded decision beats an agent's judgement.
3. A sourced fact beats a stock default.
4. When a sourced fact contradicts a recorded decision, stop and ask (rule 8); the decision is re-made in a PR.

## 12. Versions

- Use the most up-to-date version that works on this robot, for every package, driver and tool.
- Stay on an older one only for a reason written in the area doc: the newer one causes a problem here, or moving to it gives this robot nothing (JetPack, area 01).

## 13. Nothing one-off goes in the repo

- If it goes in the repo, it is production: finished, part of the tooling, and kept.
- One-off scripts, scratch tools and bootstrapping helpers do not go in the repo.
- Production does not mean bigger. Rule 1 still applies: it is the smallest thing that does the job, and it is raised as a decision point in the PR.
- If a one-off did something worth knowing, say what it did in the area doc, in a line or two.
