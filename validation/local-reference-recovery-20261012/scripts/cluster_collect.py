import argparse
import io
import json
import math
from pathlib import Path
import re
import sys
import tarfile
import time


def observed_frame(folder, phase, minimum=0, wait_seconds=0):
    if phase not in {'setup','latest'} or type(minimum) is not int or minimum < 0:
        raise ValueError('Invalid observation phase/minimum')
    if type(wait_seconds) not in (int,float) or not math.isfinite(wait_seconds) or not 0 <= wait_seconds <= 120:
        raise ValueError('Observation wait must be between 0 and 120 seconds')
    deadline = time.monotonic() + wait_seconds
    count = None
    while True:
        try:
            log = folder / ('setup.jsonl' if phase == 'setup' else 'steps.jsonl')
            lines = log.read_text().splitlines() if log.exists() else []
            entries = [json.loads(line) for line in lines]
            recorded = entries if phase == 'setup' else [entry for entry in entries if entry.get('after')]
            count = len(recorded)
            image = f'setup-{count:04d}.png' if phase == 'setup' else (recorded[-1]['after'] if recorded else 'initial.png')
            path = (folder / image).resolve()
            if Path(image).name != image or path.suffix != '.png' or not path.is_relative_to(folder.resolve()):
                raise ValueError('Screenshot path escapes the recorded run')
            if count >= minimum and path.is_file():
                return count, image
        except (OSError, json.JSONDecodeError):
            pass
        if time.monotonic() >= deadline:
            raise TimeoutError(f'Expected at least {minimum} recorded {phase} entries and an available screenshot; observed {count}. This is not a job-liveness result.')
        time.sleep(.25)


def main():
    parser = argparse.ArgumentParser(description="Stream selected recorded screenshots and metadata; not a job-liveness check")
    parser.add_argument("trials", nargs="+")
    parser.add_argument("--phase", choices=["setup", "latest"], default="setup")
    parser.add_argument("--min-count", type=int, default=0, help="Refuse an older recorded frame; zero preserves initial/setup collection")
    parser.add_argument("--wait-seconds", type=float, default=0, help="Bounded acknowledgement wait, at most 120 seconds; not a liveness check")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    states, files = [], []
    for trial in args.trials:
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", trial):
            raise ValueError("Invalid trial ID")
        folders = list((root / "runs" / trial).glob("20*"))
        if len(folders) != 1:
            raise ValueError(f"Expected exactly one run for {trial}; found {len(folders)}")
        folder = folders[0]
        state = {"trial": trial, "run": str(folder), "phase": args.phase}
        count, image = observed_frame(folder, args.phase, args.min_count, args.wait_seconds)
        state["setup_count" if args.phase == "setup" else "recorded_turns"] = count
        path = (folder / image).resolve()
        if Path(image).name != image or path.suffix != ".png" or not path.is_relative_to(folder.resolve()):
            raise ValueError("Screenshot path escapes the recorded run")
        if not path.is_file():
            raise ValueError(f"Screenshot not yet available for {trial}: {image}")
        state["source_image"] = image
        files.append((path, trial + ".png"))
        for name in ("summary.json", "progress.json", "environment.json"):
            if (folder / name).exists():
                state[name[:-5]] = json.loads((folder / name).read_text())
        states.append(state)
    with tarfile.open(fileobj=sys.stdout.buffer, mode="w|gz") as archive:
        for path, name in files:
            archive.add(path, arcname=name)
        payload = json.dumps(states, indent=2).encode()
        info = tarfile.TarInfo("state.json")
        info.size = len(payload)
        archive.addfile(info, io.BytesIO(payload))


if __name__ == "__main__":
    main()
