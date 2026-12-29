# 13 Recording, metrics, and backup

Rosbag recording, diagnostics, host metrics, and backup.

## Stock

- `ros-lyrical-rosbag2` 0.33.4-1noble.20261118.082734, apt, installed as a dependency of `ros-lyrical-ros-base`. [ros2/rosbag2](https://github.com/ros2/rosbag2)
- `ros-lyrical-diagnostic-aggregator` 4.4.7-1noble.20261118.012405, apt (`robot/apt-packages.txt`). [ros/diagnostics](https://github.com/ros/diagnostics)
- `ros-lyrical-diagnostic-updater` 4.4.7-1noble.20261118.012400, apt (`robot/apt-packages.txt`). [ros/diagnostics](https://github.com/ros/diagnostics)

## Allowed

- Stock pick installed, not wired (initial stock pack, [setup step 3](areas.md#setting-up-an-area)).

## Removed

None yet.

## Departures from stock

None yet.

## Open

- [ ] Backup: `restic` ([Ubuntu noble 0.16.4](https://packages.ubuntu.com/noble/restic)) to Garage, or none.
- [ ] Metrics: `prometheus-node-exporter` ([Ubuntu noble 1.7.0](https://packages.ubuntu.com/noble/prometheus-node-exporter)), or none.
