# TrueDepth over USB-C

The Mac runs the Grounding DINO Tiny detector and OpenCV preview. TrueDepthStreamer runs on the iPhone and serves JPEGs and per-box depth estimates over the data cable. The Mac selects a USB device through the local macOS `usbmuxd` service. The app binds port 8765 to iPhone loopback. Wi-Fi, Personal Hotspot, IP addresses and port-forwarding tools are unnecessary.

## Run

1. Connect a TrueDepth iPhone to the Mac with a data-capable cable, unlock it and trust the Mac if prompted.
2. Open `vision_pipeline/ios/TrueDepthStreamer.xcodeproj` in Xcode 16 or later. Select the physical iPhone and your signing team, then Run. Grant camera permission and keep the app in the foreground. The iPhone shows a grayscale depth image. Near surfaces appear brighter. Tap the image to read depth in meters at that point. On later runs, open the installed app.
3. From the directory containing `vision_pipeline`, set up the Mac environment once, check the USB connection and start detection.

```sh
python3.12 -m venv vision_pipeline/.venv
source vision_pipeline/.venv/bin/activate
python -m pip install -r vision_pipeline/requirements.txt
python -m vision_pipeline --probe
python -m vision_pipeline --labels bottle cup "toy cube"
```

Use `--udid DEVICE_ID` when multiple USB devices are present. The first detector run needs the model weights. With the weights cached, `HF_HUB_OFFLINE=1 python -m vision_pipeline` runs fully offline.

Click the preview and press **Space** to freeze the displayed frame and pin its depth. **R** resumes live video, including during model loading or inference. **Esc** closes the preview. The status strip shows the frame ID. Each box gets a label, confidence and distance to the visible surface, or `depth unavailable`.

## How distance is computed

For each requested preview, the app takes the next synchronized pair. It physically rotates and unmirrors each raster into the same portrait coordinate system, encodes the full RGB image and stores the depth samples in meters. It keeps the last eight transmitted depth frames and one separately retained frame for inference. Release, disconnect and app backgrounding clear the pin.

The detector returns full-resolution JPEG pixel coordinates. The phone clips each box, scales it to the paired depth raster and examines finite, positive samples in its central third. It uses the lower quartile of those readings as a foreground reference, picks a nearby-depth seed closest to the center, and averages its four-connected region within the box. The depth band is the larger of 2.5 cm and 5% of the reference depth. A region needs at least eight samples and 1% of the clipped box. These are heuristic thresholds. A box centered on a hole or an occluder can select a different surface. Values represent camera-axis depth.

## Verification

Run these from the directory containing `vision_pipeline` with the same Python environment. The first test exercises Space/R/Esc ordering and stale inference. The Swift test uses a synthetic foreground with background, invalid pixels and clipped boxes. The final test uses the connected iPhone and checks multiple boxes, retention beyond the preview history, release and expiry.

```sh
python -m unittest vision_pipeline.tests.test_preview
swiftc vision_pipeline/ios/TrueDepthStreamer/DepthFrame.swift vision_pipeline/tests/DepthFrameChecks.swift -o /tmp/truedepth-check
/tmp/truedepth-check
python -m vision_pipeline.tests.usb_round_trip
```

For a physical accuracy check, place a flat object facing the front camera. Record the perpendicular distance from the camera plane to its visible surface with a tape measure. At two or more distances, freeze the object at the center and near each edge while keeping it at the same depth. Repeat with background visible inside the box. Record the frame ID, estimate, tape reading and absolute error. Finally press Space, immediately move the object to a different measured distance, then press R and freeze again. Compare the two frame IDs and estimates to their respective tape readings.
