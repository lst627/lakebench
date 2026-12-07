"""Export recorded screenshots as an annotated MP4 (requires Pillow and ffmpeg)."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile
import textwrap

from PIL import Image, ImageDraw, ImageFont


def export(run, output, seconds):
    steps = [json.loads(line) for line in (run / "steps.jsonl").read_text().splitlines()]
    if not steps:
        raise ValueError("The run has no recorded actions")
    with Image.open(run / steps[0]["before"]) as first:
        width, height = first.size
    font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    try:
        font = ImageFont.truetype(font_path, 19)
        small = ImageFont.truetype(font_path, 14)
    except OSError:
        font = ImageFont.load_default()
        small = font
    with tempfile.TemporaryDirectory(prefix="lakebench-video-") as directory:
        temp = Path(directory)
        manifest = []
        index = 0
        for row in steps:
            action = row.get("action", {})
            for phase, fraction in (("before", .35), ("after", .65)):
                source = row.get(phase, row["before"])
                with Image.open(run / source) as screenshot:
                    frame = Image.new("RGB", (width + width % 2, height + 112 + height % 2), "#141b24")
                    frame.paste(screenshot.convert("RGB"), (0, 0))
                draw = ImageDraw.Draw(frame)
                if phase == "before" and action.get("kind") in {"click", "drag"}:
                    x, y = action["x"], action["y"]
                    draw.ellipse((x - 13, y - 13, x + 13, y + 13), outline="#ffcc33", width=3)
                    draw.line((x - 18, y, x + 18, y), fill="#ffcc33", width=2)
                    draw.line((x, y - 18, x, y + 18), fill="#ffcc33", width=2)
                    if action["kind"] == "drag":
                        draw.line((x, y, action["end_x"], action["end_y"]), fill="#ffcc33", width=3)
                label = ("DECISION" if row.get("decision_recorded") else "ACTION") if phase == "before" else "RESULT"
                if phase == "after" and not row.get("after"):
                    label = "AFTER FRAME UNAVAILABLE"
                draw.text((16, height + 10), f"{row['step'] + 1:03d}/{len(steps):03d}  {label}  |  {action.get('kind', 'unknown')}", font=font, fill="#ffcc33")
                note = action.get("note", row.get("error", ""))
                for line_num, line in enumerate(textwrap.wrap(note, width=max(20, width // 11))[:2]):
                    draw.text((16, height + 38 + line_num * 23), line, font=font, fill="white")
                draw.text((16, height + 88), "Recorded screenshots • pauses shortened • model actions and validation errors", font=small, fill="#aab9cb")
                filename = f"frame-{index:05d}.png"
                frame.save(temp / filename)
                manifest.extend([f"file '{filename}'", f"duration {seconds * fraction:.6f}"])
                index += 1
        manifest.append(f"file '{filename}'")
        (temp / "frames.txt").write_text("\n".join(manifest) + "\n")
        prefix = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-n", "-f", "concat",
                  "-safe", "0", "-i", str(temp / "frames.txt"), "-vf", "fps=30"]
        # Encoder capability varies by build: prefer libx264, else the portable
        # mpeg4 encoder. Options like -preset/-movflags are also optional.
        attempts = [
            prefix + ["-c:v", "libx264", "-preset", "medium", "-crf", "20",
                      "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(output)],
            prefix + ["-c:v", "libx264", "-pix_fmt", "yuv420p", str(output)],
            prefix + ["-c:v", "libx264", str(output)],
            prefix + ["-c:v", "mpeg4", "-q:v", "4", "-pix_fmt", "yuv420p", str(output)],
            prefix + ["-c:v", "mpeg4", "-q:v", "4", str(output)],
        ]
        base = prefix  # kept for readability of the attempts above
        last = None
        for argv in attempts:
            try:
                subprocess.run(argv, check=True)
                break
            except subprocess.CalledProcessError as error:
                last = error
                Path(output).unlink(missing_ok=True)
        else:
            raise last
    print(output.resolve())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--seconds-per-action", type=float, default=2.0)
    args = parser.parse_args()
    if args.seconds_per_action <= 0:
        parser.error("--seconds-per-action must be positive")
    export(args.run, args.output or args.run / "replay.mp4", args.seconds_per_action)


if __name__ == "__main__":
    main()
