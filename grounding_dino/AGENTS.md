# Grounding DINO detector demo

`demo.py` is the standalone entry point for testing text-prompted object
detection on an image or webcam. It loads the Hugging Face model
`IDEA-Research/grounding-dino-tiny` locally. The first inference run needs the
model weights. Dependencies are listed in `requirements.txt`.
[Installation and examples](README.md)

## Code paths

- `--image PATH` annotates one input and saves it to `--output PATH`
  (default `detections.jpg`). `--camera [INDEX]` opens a webcam preview.
  Space detects on one frame, **R** resumes, and **Q** or **Esc** exits.
- `--iphone` delegates to the vision pipeline. It accepts `--udid` and
  `--probe` for that mode. The USB connection, frame retention, and depth
  estimation live in the sibling pipeline. [Vision pipeline guide](../vision_pipeline/AGENTS.md)
- The standalone `load_detector` and the vision pipeline's detector both use
  Transformers. If a change affects prompt construction, model postprocessing,
  or box coordinates, check both paths. Detector results are label, score, and
  `[left, top, right, bottom]` in the original image's pixel coordinates.
  [Pipeline detector](../vision_pipeline/detector.py)

## Verify changes

From this directory, with the dependencies installed, check the CLI and run a
photo through the detector with a label that describes something visible.

```sh
python demo.py --help
python demo.py --image /path/to/photo.jpg --labels bottle --output /tmp/dino-check.jpg
```

Check the annotated image and printed box coordinates. For webcam changes,
exercise Space, **R**, and exit on a machine with a webcam and graphical
desktop. For iPhone changes, use the vision pipeline's USB probe.
