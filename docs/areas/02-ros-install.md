# 02 ROS install

The ROS 2 Lyrical base installation.

## Stock

- `ros-lyrical-ros-base` 0.13.0-3noble.20261118.084936, apt (`robot/apt-packages.txt`). [ros2/variants](https://github.com/ros2/variants)

## Allowed

- Stock pick installed, not wired (initial stock pack, [setup step 3](areas.md#setting-up-an-area)).
- Builder only: prefer the signed ROS upstream repository for `python3-catkin-pkg*`, `python3-rospkg*`, `python3-rosdistro*` and `python3-colcon-*`, including `python3-colcon-common-extensions`.

## Removed

- All other packages from ROS upstream are excluded. NVIDIA supplies `ros-lyrical-*`.

## Departures from stock

- NVIDIA Lyrical requires `python3-catkin-pkg-modules` and `python3-rosdistro-modules`, missing from both NVIDIA and Ubuntu Noble. Mixing the upstream modules with Ubuntu's tools failed on arm64: `python3-catkin-pkg-modules` 1.1.1-1 and `python3-catkin-pkg` 1.0.0-2 both install `catkin_pkg/__init__.py`. Use matching Python tools from one source.

## Open

- [ ] Apt pinning: `robot/apt-packages.txt` records versions as comments only, so an install takes whatever NVIDIA publishes that day. Pin exact versions, use a snapshot of NVIDIA's repo, or keep a mirror in Garage.
