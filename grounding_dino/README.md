# Grounding DINO Tiny demo

The demo imports `AutoProcessor` and `AutoModelForZeroShotObjectDetection` from Hugging Face Transformers and loads the pretrained `IDEA-Research/grounding-dino-tiny` model. The first run downloads about 690 MB of model weights. Detection runs locally.

From this directory, install the dependencies in a virtual environment.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Detect objects in a photo and save the annotated result to `detections.jpg`.

```sh
python demo.py --image /path/to/photo.jpg --labels bottle "toy cube" cup
```

Try the webcam using the same object names.

```sh
python demo.py --camera --labels bottle "toy cube" cup
```

Click the preview window and press Space to detect objects in one frame. Press **R** to return to the live preview or **Q** to quit. Use `--camera 1` to select a second camera. Each match prints its label, score, and box coordinates in pixels.

Use `--labels "red water bottle"` to try a phrase you could extract from a voice command.
