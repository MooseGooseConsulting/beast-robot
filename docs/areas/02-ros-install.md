# 02 ROS install

The ROS 2 Lyrical base installation.

## Stock

- `ros-lyrical-ros-base` 0.13.0-3noble.20261118.084936, apt (`robot/apt-packages.txt`). [ros2/variants](https://github.com/ros2/variants)

## Allowed

- Stock pick installed, not wired (initial stock pack, [setup step 3](areas.md#setting-up-an-area)).
- Builder image only (`robot/builder/Dockerfile`), tooling only — from ROS upstream noble (`packages.ros.org/ros2/ubuntu`), permitted by apt pin at priority 600, nothing else from upstream: `python3-catkin-pkg-modules` 1.1.1-1, `python3-rosdistro-modules` 1.1.0-1, and `python3-rospkg-modules` 1.6.3-1 (a dependency of `python3-rosdistro-modules`). Versions are what upstream noble shipped when measured (2026-12-21); they float until the pinning decision below. The upstream source is added only through the version-pinned `ros2-apt-source` 1.3.0 noble deb (`ros2-apt-source_1.3.0.noble_all.deb` from `ros-infrastructure/ros-apt-source` release 1.3.0, sha256 `f31d84adf5054c7d60ded0e82c0f776a77ea33af53d08f40b9ad7c94cca55296`, verified before install); the deb installs its own signed source and keyring.
- Builder image only: the colcon toolchain names (`colcon`, `python3-colcon-core`, `python3-colcon-ros`, `python3-colcon-package-information`, `python3-colcon-parallel-executor`, `python3-colcon-test-result`) may come from ROS upstream at priority 400 as a fallback only; Ubuntu noble is preferred at 990 (see `docs/build/build.md`).

## Removed

- ROS upstream `ros-lyrical-*` (every package): forbidden in the builder image by apt pin (`-1` from `packages.ros.org`). Lyrical packages come from NVIDIA only (priority 1000); no Lyrical or driver package may use the upstream source.
- ROS upstream non-`modules` variants (`python3-catkin-pkg`, `python3-rosdistro`, `python3-rospkg`): denied by the default deny for all other upstream packages. Ubuntu's `python3-catkin-pkg` and `python3-rospkg` stay Ubuntu's.
- The `ros-dev-tools` metapackage (and its `rosdep`, `vcstool`, `bloom`, `python3-colcon-common-extensions`): not installed. Ubuntu's `colcon` metapackage is the only colcon metapackage allowed; the build fetches and resolves nothing online.

## Departures from stock

- The builder image adds a second apt source — ROS upstream, tooling only — that the NVIDIA-only stock setup does not have. Reason (recorded problem, measured 2026-12-21 on native arm64 apt against the noble arm64 indexes): NVIDIA `ros-lyrical-ament-cmake-core` 2.8.8-1noble.20261117.191005 depends on `python3-catkin-pkg-modules`; NVIDIA `ros-lyrical-qt-gui` 2.11.1-1noble.20261117.204547 depends on `python3-catkin-pkg-modules`; NVIDIA `ros-lyrical-ros2doctor` 0.40.9-1noble.20261118.014753 depends on `python3-catkin-pkg-modules` and `python3-rosdistro-modules`; NVIDIA `ros-lyrical-ros2pkg` 0.40.9-1noble.20261118.011650 depends on `python3-catkin-pkg-modules`. None of `python3-catkin-pkg-modules`, `python3-rosdistro-modules` or `python3-rospkg-modules` is in the NVIDIA or Ubuntu noble arm64 indexes (Ubuntu ships only `python3-catkin-pkg` 1.0.0-2 and `python3-rospkg` 1.5.0-1, and no `python3-rosdistro`), so apt cannot satisfy those NVIDIA packages from NVIDIA + Ubuntu alone. ROS upstream noble ships the three `*-modules` packages named under Allowed; their Conflicts (`python3-catkin-pkg` << 0.3.0, `python3-rosdistro` << 0.6.0, `python3-rospkg` << 1.1.0) do not fire against Ubuntu's versions, so they coexist with Ubuntu catkin. Scope is the builder image and tooling only: apt preferences deny every other upstream package (`*` from `packages.ros.org` at `-1`), forbid upstream `ros-lyrical-*` (`-1`), and favour NVIDIA for `ros-lyrical-*` (1000) and Ubuntu noble as base (990). Widening the upstream source to any Lyrical or driver package needs a new measured reason in this doc.

## Open

- [ ] Apt pinning: `robot/apt-packages.txt` records versions as comments only, so an install takes whatever NVIDIA publishes that day — and the builder's permitted ROS tooling packages and colcon fallback float likewise. Pin exact versions, use a snapshot of NVIDIA's repo, or keep a mirror in Garage.
