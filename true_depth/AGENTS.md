# Apple TrueDepth camera sample

This directory contains Apple's UIKit and Metal sample for on-device TrueDepth
visualization. It shows a 2D depth overlay and a 3D point cloud using the
front-facing camera. The Xcode project in `../vision_pipeline/ios/` is the
entry point for the Mac's USB vision workflow. Both projects are named
`TrueDepthStreamer.xcodeproj`. [Sample overview](README.md)

## Where to make changes

- `TrueDepthStreamer/CameraViewController.swift` handles permissions,
  AVFoundation capture, synchronized RGB and depth output, preview gestures,
  interruptions, and thermal state.
- In `TrueDepthStreamer/`, `DepthToJETConverter.swift` and `VideoMixer.swift`
  drive the 2D color overlay. `PointCloud/PointCloudMetalView.mm` and
  `Shaders/PointCloud.metal` render the 3D view, and
  `Base.lproj/Main.storyboard` defines the UIKit interface.
- `Configuration/SampleCode.xcconfig` derives the sample's bundle identifier
  suffix from the selected development team. Keep signing choices local and
  consult the sample license when moving its code. [License](LICENSE.txt)

## Verify changes

Open `TrueDepthStreamer.xcodeproj` in Xcode, choose a signing team, and run on
a physical iPhone with a TrueDepth camera. The current project targets iOS 15
or later. Camera behavior requires the physical device. Grant camera access,
exercise the 2D overlay and tap-to-read depth, then switch to the point cloud
and test its gestures. A build alone verifies compilation.
