# 10 Robot model

The robot description, `robot_state_publisher`, and camera descriptions.

## Stock

- `ros-lyrical-robot-state-publisher` 3.5.6-1noble.20261118.030338, apt, installed as a dependency of `ros-lyrical-ros-base`. [ros/robot_state_publisher](https://github.com/ros/robot_state_publisher)
- `ros-lyrical-xacro` 2.1.1-3noble.20261117.202529, apt (`robot/apt-packages.txt`). [ros/xacro](https://github.com/ros/xacro)
- `ros-lyrical-depthai-descriptions` 3.4.0-1noble.20261118.031452, apt (`robot/apt-packages.txt`). [luxonis/depthai-ros](https://github.com/luxonis/depthai-ros)

## Allowed

- Stock pick installed, not wired (initial stock pack, [setup step 3](areas.md#setting-up-an-area)).

## Removed

None yet.

## Departures from stock

None yet.

## Open

- [ ] Robot model source: derive the Beast model from hardware facts and recorded decisions. Waveshare's Beast URDF ([`ugv_beast.urdf`](https://github.com/waveshareteam/ugv_ws/blob/ros2-humble-develop/src/ugv_main/ugv_description/urdf/ugv_beast.urdf)) is a reference only, not stock (`ugv_ws` is excluded from stock in [areas.md](areas.md#setting-up-an-area)); it has no `<ros2_control>` tag and no mounts for the sensors added to this robot.
