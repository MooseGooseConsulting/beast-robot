# Areas

Each area doc records what its area allows, what it removed and why, per `AGENTS.md` rules 1-3.

## Setting up an area

These steps apply once, when an area is first set up. Afterwards the area changes only through `AGENTS.md`.

1. **Pick stock.** Stock is the newest version, on the day the area is set up, that runs on this robot's platform: the Ubuntu 24.04 arm64 that the allowed JetPack ships. For ROS packages that is the version in NVIDIA's Isaac ROS apt repo; for code with no package, the newest release that builds on that platform. Kinds that count: a Lyrical package, the device maker's own driver, firmware or SDK, or an established single-purpose open-source package. Waveshare's ESP32 firmware is the device maker's; Waveshare's ROS code (`ugv_ws`) is not stock.
2. **Record it once.** The Stock section names the pick, its version and a link. It is a reference and is not updated when newer releases appear.
3. **Start Allowed.** For the areas set up on 2026-12-21, Allowed starts as the stock pick installed and not wired up (the initial stock pack), unless the area doc records a different decision.
4. **Facts from earlier work.** Measurements and recorded problems from the earlier `beast-lyrical` repository count only when re-recorded here with their original source. No code is copied from it.

## Areas

| Area | Stock pick | Status |
| --- | --- | --- |
| [01 OS and host](01-os-and-host.md) | JetPack 7.2.2 | 7.2.1 allowed (decided 2026-12-21) |
| [02 ROS install](02-ros-install.md) | `ros-lyrical-ros-base` | stock, not wired |
| [03 Motor board](03-motor-board.md) | Board firmware as shipped; `ros2_control`; `ros2_controllers` | stock, not wired |
| [04 Command path](04-command-path.md) | `twist_mux`; `nav2_collision_monitor`; `teleop_twist_joy`; `teleop_twist_keyboard` | stock, not wired |
| [05 Lidars](05-lidars.md) | `livox_ros_driver2`; `Livox-SDK2`; `ldlidar_stl_ros2` v3.0.3; `pointcloud_to_laserscan`; `laser_filters` | stock, not wired |
| [06 Cameras](06-cameras.md) | `depthai-ros` on `depthai-core` v3.13.0 (source); `usb_cam` | stock, not wired |
| [07 Odometry and localization](07-odometry-and-localization.md) | `rko_lio`; `robot_localization`; `nav2_amcl` | stock, not wired |
| [08 Mapping](08-mapping.md) | `slam_toolbox`; `rtabmap_ros` | stock, not wired |
| [09 Navigation](09-navigation.md) | `nav2_bringup`; Nav2; `m-explore-ros2` (`explore_lite`) | stock, not wired |
| [10 Robot model](10-robot-model.md) | `robot_state_publisher`; `xacro`; `depthai_descriptions` | stock, not wired |
| [11 Power and standby](11-power-and-standby.md) | Battery state via area 03 | stock, not wired |
| [12 Screen, sounds, and lights](12-screen-sounds-lights.md) | Board OLED as shipped; `sound_play`; lights via area 03 | stock, not wired |
| [13 Recording, metrics, and backup](13-recording-metrics-backup.md) | `rosbag2`; `diagnostic_aggregator`; `diagnostic_updater` | stock, not wired |
| [14 Remote operation](14-remote-operation.md) | `foxglove_bridge`; `rosbridge_server` | stock, not wired |
| [15 Operator CLI](15-operator-cli.md) | `ros2cli`; `ssh` | stock, not wired |
| [16 Deploy and checks](16-deploy-and-checks.md) | None (no stock package) | allowed, implemented; host setup open |
