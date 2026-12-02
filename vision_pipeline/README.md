# TrueDepth over USB-C

The Mac runs the Grounding DINO Tiny detector and OpenCV preview. TrueDepthStreamer runs on the iPhone and serves JPEGs and per-box depth estimates over the data cable. The Mac selects a USB device through the local macOS `usbmuxd` service. The app binds port 8765 to iPhone loopback. Wi-Fi, Personal Hotspot, IP addresses and port-forwarding tools are unnecessary.

## Run

Connect an unlocked TrueDepth iPhone to the Mac with a data-capable cable. Trust the Mac and enable Developer Mode on the phone if prompted. Automatic launch uses Xcode 16 or later and an iPhone supported by its `devicectl` tool. For an initial install, select your signing team in `vision_pipeline/ios/TrueDepthStreamer.xcodeproj`.

From the directory containing `vision_pipeline`, set up the Python environment once.

```sh
python3.12 -m venv vision_pipeline/.venv
source vision_pipeline/.venv/bin/activate
python -m pip install -r vision_pipeline/requirements.txt
```

With that environment active and TrueDepthStreamer installed, run:

```sh
python -m vision_pipeline
```

Python opens the installed app on the selected iPhone (or uses its active stream), waits for the first camera frame, then starts the Mac preview and detector. Grant camera permission on the first launch and keep the app in the foreground. The iPhone uses the original sample’s Smooth Depth setting and blends its JET colors over the camera image at 50% opacity. Tap the preview to read the filtered depth in meters.

- For the first install or after changing Swift code, run `python -m vision_pipeline --rebuild-ios`. This builds, installs, and starts the pipeline.
- Use `--probe` to check one RGB/depth round trip and exit, or `--labels bottle cup "toy cube"` to customize detection.
- Use `--udid DEVICE_ID` when multiple USB devices are present. The command lists the available IDs if a choice is needed.

The first detector run needs the model weights. With the weights cached, `HF_HUB_OFFLINE=1 python -m vision_pipeline` runs fully offline.

Click the preview and press **Space** to freeze the displayed frame and pin its depth. **R** resumes live video, including during model loading or inference. **Esc** or terminal Ctrl-C closes the Mac preview, stops the detector, and disconnects USB. The phone keeps showing its local preview until you leave the app. The status strip shows the frame ID. Each box gets a label, confidence and distance to the visible surface, or `depth unavailable`.

## How distance is computed

For each requested preview, the app takes the next synchronized pair. It physically rotates and unmirrors each raster into the same portrait coordinate system, encodes the full RGB image and stores the depth samples in meters. It keeps the last eight transmitted depth frames and one separately retained frame for inference. Release, disconnect and app backgrounding clear the pin.

The detector returns full-resolution JPEG pixel coordinates. The phone clips each box, scales it to the paired depth raster and examines finite, positive samples in its central third. It uses the lower quartile of those readings as a foreground reference, picks a nearby-depth seed closest to the center, and averages its four-connected region within the box. The depth band is the larger of 2.5 cm and 5% of the reference depth. A region needs at least eight samples and 1% of the clipped box. These are heuristic thresholds. A box centered on a hole or an occluder can select a different surface. Values represent camera-axis depth.

## Verification

Run these from the directory containing `vision_pipeline` with the same Python environment. The first test exercises Space/R/Esc ordering and stale inference. The Swift test uses a synthetic foreground with background, invalid pixels and clipped boxes. The final test uses the connected iPhone and checks multiple boxes, retention beyond the preview history, release and expiry.

```sh
python -m unittest discover -s vision_pipeline/tests
swiftc vision_pipeline/ios/TrueDepthStreamer/DepthFrame.swift vision_pipeline/tests/DepthFrameChecks.swift -o /tmp/truedepth-check
/tmp/truedepth-check
python -m vision_pipeline.tests.usb_round_trip
```

For a physical accuracy check, place a flat object facing the front camera. Record the perpendicular distance from the camera plane to its visible surface with a tape measure. At two or more distances, freeze the object at the center and near each edge while keeping it at the same depth. Repeat with background visible inside the box. Record the frame ID, estimate, tape reading and absolute error. Finally press Space, immediately move the object to a different measured distance, then press R and freeze again. Compare the two frame IDs and estimates to their respective tape readings.
