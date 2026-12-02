import argparse

import cv2
from PIL import Image


MODEL_ID = "IDEA-Research/grounding-dino-tiny"


def load_detector(labels, threshold):
    import torch
    from transformers import AutoModelForZeroShotObjectDetection, AutoProcessor

    print(f"Loading {MODEL_ID}…", flush=True)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    processor = AutoProcessor.from_pretrained(MODEL_ID)
    model = AutoModelForZeroShotObjectDetection.from_pretrained(MODEL_ID).to(device)
    model.eval()
    prompt = ". ".join(labels) + "."

    @torch.inference_mode()
    def detect(image):
        inputs = processor(images=image, text=prompt, return_tensors="pt").to(device)
        outputs = model(**inputs)
        result = processor.post_process_grounded_object_detection(
            outputs,
            inputs.input_ids,
            threshold=threshold,
            text_threshold=0.3,
            target_sizes=[(image.height, image.width)],
        )[0]
        return list(zip(result["text_labels"], result["scores"].tolist(), result["boxes"].tolist()))

    return detect


def annotate(frame, detect):
    image = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
    detections = detect(image)
    result = frame.copy()

    for label, score, box in detections:
        left, top, right, bottom = map(round, box)
        caption = f"{label} {score:.2f}"
        print(f"{caption} at ({left}, {top}, {right}, {bottom})", flush=True)
        cv2.rectangle(result, (left, top), (right, bottom), (0, 255, 0), 2)
        cv2.putText(
            result,
            caption,
            (max(0, left), max(18, top - 6)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (0, 255, 0),
            2,
            cv2.LINE_AA,
        )

    if not detections:
        print("No detections above the threshold.", flush=True)
    return result


def webcam(camera_index, detect):
    camera = cv2.VideoCapture(camera_index)
    window = "Grounding DINO Tiny"
    try:
        if not camera.isOpened():
            raise SystemExit(
                f"Could not open camera {camera_index}. Check the camera index and permissions."
            )

        print("Space: detect on one frame | R: return to live view | Q or Esc: quit", flush=True)
        result = None
        while True:
            ok, frame = camera.read()
            if not ok:
                raise SystemExit(f"Could not read a frame from camera {camera_index}.")
            cv2.imshow(window, frame if result is None else result)
            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), 27):
                return
            try:
                if cv2.getWindowProperty(window, cv2.WND_PROP_VISIBLE) == 0:
                    return
            except cv2.error:
                # Some OpenCV backends raise an error when the window closes.
                return
            if key == ord("r"):
                result = None
            if key == ord(" ") and result is None:
                result = annotate(frame, detect)
    finally:
        camera.release()
        cv2.destroyAllWindows()


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Detect text-described objects with Grounding DINO Tiny."
    )
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--image", help="Path to a local image")
    source.add_argument("--camera", type=int, nargs="?", const=0, help="Webcam index (default: 0)")
    source.add_argument("--iphone", action="store_true", help="TrueDepthStreamer over a USB cable")
    parser.add_argument("--udid", help="Select a USB device when several are attached")
    parser.add_argument("--probe", action="store_true", help="Test a USB RGB/depth round trip without loading the model")
    parser.add_argument(
        "--labels", nargs="+", default=["bottle", "toy cube", "cup"],
        help='Object names or phrases, for example: bottle "toy cube" cup',
    )
    parser.add_argument(
        "--threshold", type=float, default=0.35, help="Minimum detection score (default: 0.35)"
    )
    parser.add_argument(
        "--output", default="detections.jpg", help="Annotated image path (default: detections.jpg)"
    )
    args = parser.parse_args(argv)
    if (args.probe or args.udid) and not args.iphone:
        parser.error("--probe and --udid require --iphone")
    if not 0 < args.threshold <= 1:
        parser.error("--threshold must be greater than 0 and at most 1")
    labels = [label.strip().rstrip(".").strip().lower() for label in args.labels]
    if not all(labels):
        parser.error("--labels must contain nonempty object names")

    if args.iphone:
        # Also support launching demo.py directly from its own directory.
        if not __package__:
            import sys
            from pathlib import Path
            sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        from vision_pipeline.preview import run
        try:
            run(labels, args.threshold, args.udid, args.probe)
        except (OSError, RuntimeError) as exc:
            raise SystemExit(str(exc)) from exc
        return

    if args.image is not None:
        frame = cv2.imread(args.image)
        if frame is None:
            parser.error(f"could not read image: {args.image}")

    detect = load_detector(labels, args.threshold)
    if args.image is not None:
        result = annotate(frame, detect)
        if not cv2.imwrite(args.output, result):
            raise SystemExit(f"Could not save {args.output}.")
        print(f"Saved {args.output}")
    else:
        webcam(args.camera, detect)


if __name__ == "__main__":
    main()
