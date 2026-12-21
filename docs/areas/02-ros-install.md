# 02 ROS install

The ROS 2 Lyrical base installation.

## Stock

- `ros-lyrical-ros-base` 0.13.0-3noble.20261118.084936, apt (`robot/apt-packages.txt`). [ros2/variants](https://github.com/ros2/variants)

## Allowed

- Stock pick installed, not wired (initial stock pack, [setup step 3](areas.md#setting-up-an-area)).

## Removed

None yet.

## Departures from stock

None yet.

## Open

- [ ] Apt pinning: `robot/apt-packages.txt` records versions as comments only, so an install takes whatever NVIDIA publishes that day. Pin exact versions, use a snapshot of NVIDIA's repo, or keep a mirror in Garage.
