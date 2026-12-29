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
- A change to the code updates the doc it touches, in the same change.
- A line stays only while someone would get it wrong without it. When that stops being true, delete it.

## 3. Nothing one-off goes in the repo

- If it goes in the repo, it is production: finished, part of the tooling, and kept.
- One-off scripts, scratch tools and bootstrapping helpers do not go in the repo.
- Production does not mean bigger. Rule 1 still applies: it is the smallest thing that does the job, and it is raised as a decision point in the PR.
- If a one-off did something worth knowing, say what it did in the doc for that part of the robot, in a line or two.

## 4. Use the most up-to-date version that works

- This goes for every package, driver and tool on this robot.
- Stay on an older one only for a reason written in the docs: the newer one causes a problem here, or moving to it gives this robot nothing (JetPack, area 01).

## 5. Our own numbers need a reason

- Every limit, timeout, rate or threshold in our own code has its reason next to it: a line in the vendor's code, a hardware fact with its source, or a problem seen on this robot.
- With no reason, the number and what it controls go, or the number is measured on the robot and that measurement becomes its reason.
- Safety numbers are no exception.

## 6. What goes where

- Code and configuration: this repo.
- Secrets: Doppler.
- Bulk data and binaries (recordings, maps, CAD, photos): Garage.
- This repo is public. Use hostnames, never IP addresses, and keep details of the house out of it.
- Software on the robot that nobody decided on gets removed. It is not worked around or kept "just in case".

## 7. One owner per exclusive device

- Exactly one process opens each exclusive device: the motor board's serial port, the OAK-D Lite, each lidar.
- Everything else gets that device's data over ROS topics. This needs no extra node or arbitration.

## 8. One publisher per transform

- In anything that runs together, one node publishes `odom → base_footprint` and one publishes `map → odom`.
- A conflict is fixed by switching a publisher off.

## 9. When unsure, stop and ask

- When a rule, a decision or a fact is unclear, say so in the PR or ask the owner.
- Fill a gap only with what the docs, a vendor's source or a measurement supports. Never with a guess, a new layer, or something copied from another codebase or another robot.

## 10. Docs

- Write down only what we would not already know from the code or the git history.
- Docs say what is, not what happened. Dates that are facts, such as versions and when a measurement was taken, belong.
- Only the root has a `README.md`. Every other doc is named for what it describes.
