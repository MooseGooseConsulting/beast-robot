# beast-robot

A ROS 2 Lyrical stack for a Waveshare UGV Beast (Jetson Orin Nano), built up from stock.

## Start here

- [Agent rules](AGENTS.md) — the rules this project works under.
- [Areas](docs/areas/areas.md) — hardware and software decisions, their reasons and open questions.
- [Build spec](docs/build/build.md) — how software with no apt package is to be built, and what each build records.

## Current status

The [apt packages](robot/apt-packages.txt) and [source dependencies](robot/sources.repos) describe the intended stack. They are not a working robot release. [Deployment and rollback](docs/areas/16-deploy-and-checks.md) are still open decisions.
