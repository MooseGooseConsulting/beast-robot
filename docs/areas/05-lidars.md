# 05 Lidars

The Livox Mid-360S, the LDROBOT D500 (STL-19P), and pointcloud-to-scan conversion.

## Stock

- `livox_ros_driver2` 1.2.6, source (`robot/sources.repos`). [livox_ros_driver2 1.2.6](https://github.com/Livox-SDK/livox_ros_driver2/releases/tag/1.2.6)
- `Livox-SDK2` v1.3.1, source (`robot/sources.repos`). [Livox-SDK2 v1.3.1](https://github.com/Livox-SDK/Livox-SDK2/releases/tag/v1.3.1)
- `ldlidar_stl_ros2` v3.0.3, source (`robot/sources.repos`). The D500 is the LDROBOT STL-19P, which speaks the LD19 protocol (47-byte packets at 230400 baud), so the driver reads it in LD19 mode. [ldlidar_stl_ros2 v3.0.3](https://github.com/ldrobotSensorTeam/ldlidar_stl_ros2/releases/tag/v3.0.3), [Waveshare D500 LiDAR Kit](https://files.waveshare.com/wiki/D500-LiDAR-Kit/)
- `ros-lyrical-pointcloud-to-laserscan` 2.1.1-1noble.20261118.053423, apt (`robot/apt-packages.txt`). [ros-perception/pointcloud_to_laserscan](https://github.com/ros-perception/pointcloud_to_laserscan)
- `ros-lyrical-laser-filters` 2.3.2-3noble.20261118.031952, apt (`robot/apt-packages.txt`). [ros-perception/laser_filters](https://github.com/ros-perception/laser_filters)

## Allowed

- Stock pick installed, not wired (initial stock pack, [setup step 3](areas.md#setting-up-an-area)).

## Removed

None yet.

## Departures from stock

None yet.

## Open

- [ ] Build `Livox-SDK2`, `livox_ros_driver2` and `ldlidar_stl_ros2` on Lyrical arm64. None has been built yet.
- [ ] Run unmodified `ldlidar_stl_ros2` v3.0.3 on the D500. It has not run on this robot; if it fails, record why and try LDROBOT's [`ldlidar_ros2`](https://github.com/ldrobotSensorTeam/ldlidar_ros2).
