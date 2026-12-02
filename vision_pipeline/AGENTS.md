# USB vision pipeline

The Mac runs Grounding DINO Tiny and an OpenCV preview. The iPhone pairs RGB
with TrueDepth data and answers per-box depth requests over USB. Run
`python -m vision_pipeline` from the repository root with the Python
environment active. Use the Xcode project under `ios/` for this workflow.
[Setup and verification](README.md)

## Code map

- `__main__.py` parses labels, threshold, device selection, and the USB probe.
  `usb.py` selects a wired device through macOS `usbmuxd` and connects to
  the iPhone app's loopback port 8765. When available in the checkout,
  `ios_launcher.py` handles launch through Xcode's `devicectl` and the
  `--rebuild-ios` build and install path.
- `phone.py` serializes socket requests and gives control requests priority
  over the next preview JPEG. Update it alongside
  `ios/TrueDepthStreamer/USBPreview.swift` when changing the wire format.
  The protocol uses a four-byte big-endian JSON length, followed by JSON and
  JPEG bytes for `next` replies.
- `preview.py` owns the OpenCV loop, the frozen-frame state, and the
  inference process. `detector.py` loads the model and returns labels, scores,
  and boxes in original image pixels.
- `ios/TrueDepthStreamer/Camera.swift` captures and normalizes the
  synchronized RGB and depth frames. `USBPreview.swift` manages the frame
  history and pin. `DepthFrame.swift` maps boxes onto the depth raster and
  estimates foreground depth.

## Contracts to preserve

- Send detector boxes as `[left, top, right, bottom]` in full JPEG pixels,
  using a top-left origin. RGB and depth are aligned in portrait and
  unmirrored. A measurement is camera-axis depth in meters or `null` when
  unavailable. The pipeline uses these values for preview annotations.
- On Space, retain the exact displayed frame ID. R releases the pin and
  resumes live video while inference can still be running. The inference
  token prevents a stale result from being applied to a new freeze.
- The iPhone keeps eight recent frames and one separately retained frame.
  Release, disconnect, or backgrounding clears the pin. Use matching frame
  IDs for retain, measure, and release.

## Verify changes

From the repository root, with the dependencies in `requirements.txt`
installed, run the Python unit tests. For changes to box mapping or depth
estimation, compile and run the synthetic Swift checks.

```sh
python -m unittest discover -s vision_pipeline/tests
swiftc vision_pipeline/ios/TrueDepthStreamer/DepthFrame.swift vision_pipeline/tests/DepthFrameChecks.swift -o /tmp/truedepth-check
/tmp/truedepth-check
```

Use a connected, unlocked TrueDepth iPhone running the app to exercise the
USB handshake and frame lifetime. `--probe` checks a single round trip without
loading the model. The round-trip test checks retention past the recent-frame
history, multi-box replies, release, and expiry.

```sh
python -m vision_pipeline --probe
python -m vision_pipeline.tests.usb_round_trip
```
