# 03 Motor board

The Waveshare ESP32 motor board, its firmware, and the `ros2_control` stack above it.

## Stock

- Board firmware as shipped. Not in `robot/apt-packages.txt` or `robot/sources.repos`. [waveshareteam/ugv_base_ros](https://github.com/waveshareteam/ugv_base_ros)
- `ros-lyrical-ros2-control` 6.9.0-1noble.20261118.053928, apt (`robot/apt-packages.txt`). [ros-controls/ros2_control](https://github.com/ros-controls/ros2_control)
- `ros-lyrical-ros2-controllers` 6.9.0-1noble.20261118.053539, apt (`robot/apt-packages.txt`). Provides `diff_drive_controller`, `joint_state_broadcaster`, `imu_sensor_broadcaster` and `battery_state_broadcaster`. [ros-controls/ros2_controllers](https://github.com/ros-controls/ros2_controllers)

## Allowed

- Stock pick installed, not wired (initial stock pack, [setup step 3](areas.md#setting-up-an-area)).

## Removed

None yet.

## Departures from stock

None yet.

## Open

- [ ] Board firmware: keep what is on the board, or flash Waveshare's latest. The installed version is not known, and the firmware repo has no releases.
- [ ] Hardware plugin: no `ros2_control` plugin for this board exists. We write one.
