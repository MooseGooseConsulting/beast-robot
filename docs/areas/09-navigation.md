# 09 Navigation

Nav2 navigation and frontier exploration.

## Stock

- `ros-lyrical-nav2-bringup` 1.5.2-2noble.20261118.094609, apt (`robot/apt-packages.txt`). [navigation2](https://github.com/ros-navigation/navigation2)
- `ros-lyrical-navigation2` 1.5.2-2noble.20261118.075916, apt, installed as a dependency of `ros-lyrical-nav2-bringup`. [navigation2](https://github.com/ros-navigation/navigation2)
- `m-explore-ros2` (`explore_lite`), commit `326cf8a` on `main`, source (`robot/sources.repos`). It has no releases. [m-explore-ros2](https://github.com/robo-friends/m-explore-ros2)

## Allowed

- Stock pick installed, not wired (initial stock pack, [setup step 3](areas.md#setting-up-an-area)).

## Removed

None yet.

## Departures from stock

None yet.

## Open

- [ ] Docking: Nav2's bringup starts `docking_server` ([navigation_launch.py](https://github.com/ros-navigation/navigation2/blob/main/nav2_bringup/launch/navigation_launch.py)); this robot has no dock. Keep or remove.
- [ ] Build `explore_lite` on Lyrical arm64. It is not packaged and has not been built yet.
