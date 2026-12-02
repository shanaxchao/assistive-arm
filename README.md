# Assistive Arm

This senior design repository contains a simulated UR5e pick-and-place demo
with keyboard and voice control, plus a vision prototype that detects objects
and measures their depth using an iPhone's TrueDepth camera.

## Pick and place in simulation

The Docker demo runs ROS 2 Jazzy, MoveIt 2, and Gazebo Harmonic with a UR5e and
a two-finger gripper. Start the container and launch the three-cube scene by
following the [simulation setup guide](robot_arm_sim/keyboard_grab_demo/README.md).

- **Keyboard.** Enter `red`, `green`, or `blue` to pick up the matching cube
  and return it to its starting position. The demo gets cube poses from Gazebo.
- **Voice.** With the same scene running, start `python3 transcriber.py` on
  host after installing the microphone and speech recognition dependencies.
  Whisper Tiny transcribes commands such as “pick up the red cube,” and the
  listener sends the selected color to the running container.
  [Voice control setup](robot_arm_sim/keyboard_grab_demo/README.md#control-the-demo-by-voice)
- **Coordinate control.** The guide also covers moving the simulated tool to
  an XYZ target and picking up a single cube at a supplied position.
  [Other simulation commands](robot_arm_sim/keyboard_grab_demo/README.md#other-simulation-commands)

## Object detection and depth over USB

The [vision pipeline](vision_pipeline/README.md) pairs an iPhone with a Mac over
a data-capable USB cable. The iPhone app captures synchronized RGB and depth
frames. On the Mac, Grounding DINO Tiny detects objects from text prompts
such as `bottle` or `toy cube`. The Mac sends each detection box back to the
phone for a camera-axis depth estimate, then displays the result in meters.

After initial setup, connect the iPhone and run `python -m vision_pipeline`
to launch TrueDepthStreamer and start the Mac preview. Press **Space** to freeze a frame and
detect objects, **R** to resume, or **Esc** to close.
[Setup and verification](vision_pipeline/README.md#run)

Automatic grasping from these detections would require transforming camera
measurements into the arm's coordinate frame and passing targets to the motion
planner.

## Other demos and reference code

- [Standalone Grounding DINO demo](grounding_dino/README.md) detects
  text-described objects in a photo or webcam frame.
- [TrueDepth camera sample](true_depth/README.md) shows 2D depth and 3D point
  cloud visualization on the iPhone.
- [Keyboard joint controller](robot_arm_sim/keyboard_controller_demo/) sends
  preset joint trajectories to a custom six-axis Gazebo arm. Its ROS package
  setup expects a directory layout and resource files beyond the source files
  checked in here.
