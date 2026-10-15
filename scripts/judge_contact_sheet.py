import argparse
from pathlib import Path
import sys
import textwrap

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lakebench.judge_evidence import load_packet


def main():
    parser = argparse.ArgumentParser(description='Private visual review aid; the API judge receives original PNGs')
    parser.add_argument('--bundle', required=True, type=Path)
    parser.add_argument('--packet-id', required=True)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--cell-width', type=int, default=480)
    parser.add_argument('--first-decision', type=int)
    parser.add_argument('--last-decision', type=int)
    args = parser.parse_args()
    if not 320 <= args.cell_width <= 1000 or args.output.exists():
        raise ValueError('Use a new output path and a cell width between 320 and 1000')
    packet, _, _ = load_packet(args.bundle, args.packet_id)
    actions = {entry['decision']: entry['action'] for entry in packet['untrusted_trajectory_data']}
    frames = [frame for frame in packet['frames']
              if (args.first_decision is None or frame['decision'] >= args.first_decision)
              and (args.last_decision is None or frame['decision'] <= args.last_decision)]
    if not frames:
        raise ValueError('Requested range has no packet frames')
    with Image.open(args.bundle / frames[0]['asset']) as first_image:
        image_height = round(args.cell_width * first_image.height / first_image.width)
    cell_height = image_height + 48
    sheet = Image.new('RGB', (args.cell_width * 2, cell_height * ((len(frames) + 1) // 2)), 'white')
    drawing = ImageDraw.Draw(sheet)
    for index, frame in enumerate(frames):
        horizontal = index % 2 * args.cell_width
        vertical = index // 2 * cell_height
        action = actions[frame['decision']]
        label = f'{frame["ref"]} | {action.get("kind")} ({action.get("x")},{action.get("y")}) -> ({action.get("end_x")},{action.get("end_y")})'
        drawing.text((horizontal + 5, vertical + 3), label, fill='black')
        drawing.text((horizontal + 5, vertical + 18), textwrap.shorten(action.get('public_action_note', ''), width=70), fill='black')
        with Image.open(args.bundle / frame['asset']) as image:
            image = image.convert('RGB').resize((args.cell_width, image_height))
            sheet.paste(image, (horizontal, vertical + 48))
    sheet.save(args.output)
    print(args.output)


if __name__ == '__main__':
    main()
