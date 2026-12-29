# beast-robot — agent rules

ROS 2 Lyrical stack for a Waveshare UGV Beast (Jetson Orin Nano), built up from stock. Before working in an area, read its doc in `docs/areas/`. Before building, read `docs/build/build.md`.

These rules are for whoever reviews a PR as much as for whoever writes it. A reviewer applies them to the diff.

## 1. Challenge every addition

- Every time you do something, or every time a change needs to be made, go through a process that involves determining the responsible party or the area of code this should fall under.
- Be incredibly aware of prior art, including and especially vendor or upstream code.
- Above all, don't start writing your own solution for everything. That's a critical, critical failure.
- You're not a unique snowflake. People have had this problem before, whatever your problem is.
- Before you call something a problem, or write or keep code to handle it, say what the package or tool that owns it already does, with a link. If you still want our own code, give the date the problem really happened and say why the package's way isn't enough. If you can't, don't raise it and don't build it.
- Before adding anything of our own (a node, script, package, setting, check or wrapper), look for what already does the job:
  - something already in this repo or on the robot: use it or extend it;
  - something upstream (the ROS package, the vendor driver, a newer release): take that.
- Looking means reading the code. Read how the package you are working with already does the thing: its source, its parameters and its own tools. That source is not in this checkout, because packages are installed from apt; each area doc links it, so read it there, at the version we install. Its README, a search result or what you remember is not enough. For example, RTAB-Map manages its own databases: read how before writing anything that manages them.
- We write our own only when neither does the job. That is a decision, so raise it as an explicit decision point in the PR: what we are adding, what you read (the file or link), and why it didn't fit. Do not write an ADR or any other decision file for it.
- What we do add is the smallest thing that does the job. No extra checks, fallbacks or safeguards ride along with it.

## 2. Key decisions get written down

- When we make a key decision, write it down right then, before moving on: what, the date and why, in a line or two.
- It goes in the doc for that part of the robot, or at the very least in a comment next to the code.
- Write only what was actually decided. Your own choice is not a decision: raise it as a decision point in the PR.
- No ADRs and no decision lists.
- Before working on a part of the robot, read its doc.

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

## 6. This repo is public

- No secrets, IP addresses or details of the house go in it. Use hostnames.
- Secrets live in Doppler. Bulk data and binaries (recordings, maps, CAD, photos) live in Garage.

## 7. Docs

- Write down only what we would not already know from the code or the git history.
- Docs say what is, not what happened. Dates that are facts, such as versions and when a measurement was taken, belong.
- Only the root has a `README.md`. Every other doc is named for what it describes.
