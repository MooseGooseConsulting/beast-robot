# 04 Command path

Velocity command sources, command arbitration, and the collision monitor.

## Stock

- `ros-lyrical-twist-mux` 4.5.1-3noble.20261118.015246, apt (`robot/apt-packages.txt`). [ros-teleop/twist_mux](https://github.com/ros-teleop/twist_mux)
- `ros-lyrical-nav2-collision-monitor` 1.5.2-2noble.20261118.062659, apt (`robot/apt-packages.txt`). [navigation2](https://github.com/ros-navigation/navigation2)
- `ros-lyrical-teleop-twist-joy` 2.6.5-3noble.20261118.053436, apt (`robot/apt-packages.txt`). [ros-teleop/teleop_twist_joy](https://github.com/ros-teleop/teleop_twist_joy)
- `ros-lyrical-teleop-twist-keyboard` 2.4.1-3noble.20261118.011357, apt (`robot/apt-packages.txt`). [ros-teleop/teleop_twist_keyboard](https://github.com/ros-teleop/teleop_twist_keyboard)

## Allowed

- Stock pick installed, not wired (initial stock pack, [setup step 3](areas.md#setting-up-an-area)).

## Removed

- E-stop. Reason: it was copied from TurtleBot and Clearpath without the reason they have one, and that reason doesn't apply to this robot.

## Departures from stock

None yet.

## Open

- [ ] Collision monitor: Nav2's bringup runs it on Nav2's own commands only (`cmd_vel_smoothed` to `cmd_vel`, [nav2_params.yaml](https://github.com/ros-navigation/navigation2/blob/main/nav2_bringup/params/nav2_params.yaml)). Keep it as Nav2 ships it, or remove it.
- [ ] `twist_mux`: needed only when more than one source drives the robot (Foxglove and Nav2). Keep or remove.
- [ ] Teleop: Foxglove's teleop panel only, or also `teleop_twist_joy` / `teleop_twist_keyboard`.
