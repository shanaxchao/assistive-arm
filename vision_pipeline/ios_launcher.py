"""Build, install, and foreground TrueDepthStreamer on the selected USB device."""

import json
import os
from pathlib import Path
import subprocess


PROJECT = Path(__file__).resolve().parent / "ios" / "TrueDepthStreamer.xcodeproj"


def launch_ios(udid, rebuild):
    env = os.environ.copy()
    # A Mac can have full Xcode installed while xcode-select points at CommandLineTools.
    if "DEVELOPER_DIR" not in env:
        selected = subprocess.check_output(["xcode-select", "-p"], text=True).strip()
        standard = Path("/Applications/Xcode.app/Contents/Developer")
        if not (Path(selected) / "usr/bin/devicectl").exists() and standard.is_dir():
            env["DEVELOPER_DIR"] = str(standard)

    build = ["xcrun", "xcodebuild", "-project", str(PROJECT), "-scheme", PROJECT.stem,
             "-configuration", "Debug", "-destination", f"id={udid}", "-destination-timeout", "15"]

    def run(command, stage, *, capture=False):
        try:
            return subprocess.run(command, env=env, check=True, text=True,
                                  stdout=subprocess.PIPE if capture else None).stdout
        except (OSError, subprocess.CalledProcessError) as exc:
            raise RuntimeError(stage) from exc

    settings_json = run([*build, "-showBuildSettings", "-json"],
                        "Could not resolve the iOS project settings. Check Xcode and device pairing.", capture=True)
    try:
        settings = next(entry["buildSettings"] for entry in json.loads(settings_json)
                        if entry["target"] == PROJECT.stem)
        bundle_id = settings["PRODUCT_BUNDLE_IDENTIFIER"]
        product = Path(settings["TARGET_BUILD_DIR"]) / settings["FULL_PRODUCT_NAME"]
    except (ValueError, KeyError, StopIteration) as exc:
        raise RuntimeError("Xcode did not return the expected TrueDepthStreamer build settings.") from exc
    if rebuild:
        print("Building TrueDepthStreamer…", flush=True)
        run([*build, "-allowProvisioningUpdates", "build"],
            "TrueDepthStreamer build failed. Check the signing team in Xcode and the build output above.")
        run(["xcrun", "devicectl", "device", "install", "app", "--device", udid, "--timeout", "90", str(product)],
            "Built TrueDepthStreamer, but installation failed. Check the iPhone and Xcode output.")

    print("Launching TrueDepthStreamer…", flush=True)
    run(["xcrun", "devicectl", "device", "process", "launch", "--device", udid, "--timeout", "30",
         bundle_id],
        "Could not launch TrueDepthStreamer. Unlock the iPhone and check Developer Mode. "
        "If the app needs installing, run python -m vision_pipeline --rebuild-ios.")
