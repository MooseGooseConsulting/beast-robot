# Reviewing beast-robot

Review the diff against [AGENTS.md](AGENTS.md) and the relevant [area decisions](docs/areas/areas.md). Treat **Open** items as questions, not requirements.

- For anything the PR adds of our own (a node, script, package, setting, check or wrapper), apply `AGENTS.md` rule 1: say so when something already in this repo, on the robot or upstream does the job, and when extra checks, fallbacks or safeguards ride along with the change. When the PR adds something a package we use may already do, read that package's code and say what it already does; a PR that does not name what its author read gets asked.
- For any new file, apply `AGENTS.md` rule 13: flag one-off scripts, scratch tools and one-time helpers, and files that sit apart from the code they work with.
- For settings, patches and version changes, check the recorded reason against the area's **Allowed** and **Removed** sections.
- For build changes, compare the [build rules](docs/build/build.md) with the [apt packages](robot/apt-packages.txt) and [source pins](robot/sources.repos).
- For runtime changes, look for two processes opening the same device or publishing the same transform in a single launch configuration.
- For bug fixes, check that the regression test would fail before the fix, or that the PR describes the on-robot check for a hardware-only failure.

Point to the changed line and explain the failure or the decision it contradicts. Skip style preferences and unrelated work. Never quote exposed secrets or private data in a review.
