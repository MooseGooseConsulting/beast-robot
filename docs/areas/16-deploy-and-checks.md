# 16 Deploy and checks

How built software and host setup get onto the robot, and how the result is checked.

## Stock

None: no stock package covers this area.

## Allowed

None decided yet.

## Removed

None yet.

## Departures from stock

None yet.

## Open

- [ ] How a build gets onto the robot. Nothing does this yet. Decide when there is a package to put there.
- [ ] Checks. `robot/ci/` and the commit hooks were built without a decision: `.pre-commit-config.yaml` on staged files, `robot/ci/checks.sh` on each PR (`.github/workflows/checks.yml`), and the ARM build for `robot/**` changes (`.github/workflows/arm-build.yml`).
- [ ] Host setup tool: Ansible ([Ubuntu noble `ansible` 9.2.0](https://packages.ubuntu.com/noble/ansible)) or another. Shared with area 01.
