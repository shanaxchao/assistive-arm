import argparse


def main():
    parser = argparse.ArgumentParser(description="Preview TrueDepth RGB frames and detect objects over USB.")
    parser.add_argument("--udid", help="Select a USB device when several are attached")
    parser.add_argument("--rebuild-ios", action="store_true", help="Build and install TrueDepthStreamer before launch")
    parser.add_argument("--probe", action="store_true", help="Check one USB RGB/depth round trip")
    parser.add_argument("--labels", nargs="+", default=["bottle", "toy cube", "cup"])
    parser.add_argument("--threshold", type=float, default=0.35, help="Minimum detection score")
    args = parser.parse_args()
    if not 0 < args.threshold <= 1:
        parser.error("--threshold must be greater than 0 and at most 1")
    labels = [label.strip().rstrip(".").strip().lower() for label in args.labels]
    if not all(labels):
        parser.error("--labels must contain nonempty object names")

    from .preview import run
    try:
        run(labels, args.threshold, args.udid, args.probe, args.rebuild_ios)
    except KeyboardInterrupt:
        raise SystemExit(130) from None
    except (OSError, RuntimeError) as exc:
        raise SystemExit(str(exc)) from exc


if __name__ == "__main__":
    main()
