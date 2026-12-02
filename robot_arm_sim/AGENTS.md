# Robot arm simulation

## Choose the demo

- `keyboard_grab_demo/` is the Docker-based UR5e pick-and-place demo.
  It runs ROS 2 Jazzy, MoveIt 2, and Gazebo Harmonic with a two-finger gripper.
  [Run and setup instructions](keyboard_grab_demo/README.md)
- `keyboard_controller_demo/` is a custom six-joint Gazebo prototype.
  `keyboard_node.py` publishes preset joint trajectories to
  `/arm_controller/joint_trajectory`. The files are checked in flat, while
  `setup.py` and `sim.launch.py` expect a ROS package with `resource/`,
  `launch/`, `config/`, `urdf/`, and an importable `robot_arm_sim` module.
  Use the Docker demo for a runnable checkout. [Prototype source](keyboard_controller_demo/)

## UR5e code and interfaces

- `color_demo.launch.py` includes `pickup.launch.py` and uses
  `color_demo.py --spawn-only` to spawn the three cubes. The interactive CLI,
  `--color`, and `--sequence` use the same pick-and-return cycle.
- `ColorDemo` in `color_demo.py` reads each cube's current pose from Gazebo.
  It updates MoveIt's collision scene, tracks the held cube as attached
  geometry, and checks the return pose. Spawn coordinates initialize the scene.
- `Pickup` in `pick_box.py` handles Gazebo pose queries, planning, Cartesian
  motions, and gripper commands. Positions are in meters relative to
  `base_link`. Pickup targets `pickup_center`; `move_to_pose.py` targets
  `tool0` and executes motion only when passed `--execute`.
- The repository-root voice listener runs on the host and calls
  `color_demo.py --color COLOR` through `docker exec`. Keep that interface
  aligned with the container name `senior-design-ros2-gazebo` and mounted
  path `/workspace/ros2-gazebo`. [Voice entry point](../transcriber.py)

## Verify changes

From `keyboard_grab_demo/`, use `./start.sh` and `./shell.sh`. Only that
directory is mounted into the container. Launch the scene and wait for
`Red, green, and blue cubes are ready.`

```sh
ros2 launch /workspace/ros2-gazebo/color_demo.launch.py
```

In a second container shell, exercise all three pick-and-return cycles.

```sh
python3 /workspace/ros2-gazebo/color_demo.py --sequence red green blue
```

Check the reported return errors against the demo's 15 mm and 10 degree
tolerances. Restart the launch to reset the scene after a failed run.
