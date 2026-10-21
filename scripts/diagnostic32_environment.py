"""Fresh replay and pixel-only evidence for the two diagnostic checkpoints."""
import hashlib
import json
from pathlib import Path
import sys
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'validation/collection-c2-20261015'))

from diagnostic32 import CROP, digest, write_json
from diagnostic32_images import region_features, checkpoint_distance, evaluate_success
from flashadventure_environment import AuthorEmbed


def click_action(horizontal, vertical):
    return {'kind': 'click', 'x': horizontal, 'y': vertical, 'end_x': None, 'end_y': None,
            'key': None, 'milliseconds': 100, 'note': 'Model-free checkpoint replay', 'memory': ''}


def send_input(page, action, full=False):
    from lakebench.core import Action, execute
    rectangle = {'x': 0, 'y': 0, 'width': 1280, 'height': 900} if full else CROP
    execute(page, Action.model_validate(action), rectangle)
    page.wait_for_timeout(750)


def capture(page, folder, name, checkpoint):
    path = folder / (name + '.png')
    png = page.screenshot(path=str(path), clip=CROP)
    return {'image': path.name, 'sha256': digest(path),
            'checkpoint_features': region_features(png, checkpoint['checkpoint_regions']),
            'success_features': region_features(png, checkpoint['success_regions'])}


def prepare_checkpoint(browser, game, checkpoint, folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=False)
    context = browser.new_context(viewport={'width': 1280, 'height': 900}, device_scale_factor=1, locale='en-US')
    page = context.new_page()
    resources = []
    adapter = None
    if game == 'office':
        adapter = AuthorEmbed('computer-office-escape')
        adapter.attach(page, folder, SimpleNamespace(crop=list(CROP.values())))
    else:
        def on_response(response):
            from lakebench.provenance import game_resource_record
            record = game_resource_record(response)
            if record is not None:
                resources.append(record)
                write_json(folder / 'game-resources.json', resources)
        page.on('response', on_response)
    page.goto(checkpoint['url'], wait_until='domcontentloaded', timeout=60000)
    if adapter is not None:
        adapter.arrange(page, folder, SimpleNamespace(crop=list(CROP.values())))
    page.wait_for_timeout(5000)
    page.screenshot(path=str(folder / 'setup-page.png'))
    if game == 'office':
        setup = [click_action(845, 619)]
    else:
        setup = [click_action(647, 475),
                 {'kind': 'wait', 'x': None, 'y': None, 'end_x': None, 'end_y': None,
                  'key': None, 'milliseconds': 5000, 'note': 'Wait for Ruffle', 'memory': ''},
                 click_action(996, 251), click_action(638, 603), click_action(635, 558)]
    setup_records = []
    for index, action in enumerate(setup):
        send_input(page, action, full=True)
        name = f'setup-{index:02d}.png'
        page.screenshot(path=str(folder / name))
        setup_records.append({'action': action, 'after': name, 'sha256': digest(folder / name)})
    page.wait_for_timeout(5000)
    write_json(folder / 'setup.json', setup_records)
    if browser.version != '153.0.8010.12':
        raise ValueError('The browser differs from the accepted player runtime')
    if adapter is not None:
        environment = adapter.write(folder)
        if environment['build_sha256'] != checkpoint['build_sha256']:
            raise ValueError('Office author build changed')
    else:
        environment = {'game_resources': resources}
        if not any(row['status'] == 200 and row['sha256'] == checkpoint['build_sha256'] for row in resources):
            raise ValueError('The accepted Lake SWF was not observed')
    environment.update(browser=browser.version, fresh_context=True, restoration=False, audio_observations=False)
    write_json(folder / 'environment.json', environment)
    records = [capture(page, folder, 'prefix-00', checkpoint)]
    if checkpoint.get('detector_path'):
        distance = checkpoint_distance((folder / records[0]['image']).read_bytes(), checkpoint, 'first_scene')
        if distance > checkpoint['checkpoint_threshold']:
            raise ValueError(f'The fresh playable first scene did not reproduce: distance={distance}')
    for index, action in enumerate(checkpoint['prefix'], 1):
        send_input(page, action)
        records.append(capture(page, folder, f'prefix-{index:02d}', checkpoint) | {'action': action})
    write_json(folder / 'prefix.json', records)
    if checkpoint.get('detector_path'):
        png = (folder / records[-1]['image']).read_bytes()
        distance = checkpoint_distance(png, checkpoint, 'checkpoint')
        write_json(folder / 'checkpoint-distance.json', {'distance': distance, 'threshold': checkpoint['checkpoint_threshold']})
        if distance > checkpoint['checkpoint_threshold']:
            raise ValueError(f'Checkpoint view/inventory did not reproduce: distance={distance}; no model call allowed')
        if evaluate_success(png, checkpoint)['matched']:
            raise ValueError('The local objective was already achieved during setup')
    return context, page, records, adapter


def reference_config(preparation):
    return {'office': {
        'url': 'https://masasgames.com/computerofficeescape',
        'build_sha256': preparation['office_build_sha256'],
        'prefix': [click_action(action['x'], action['y']) for action in preparation['office_prefix']],
        'suffix': [click_action(horizontal, vertical) for horizontal, vertical, count in
                   [(350, 185, 1), (450, 185, 4), (350, 285, 3)] for attempt in range(count)],
        'checkpoint_regions': [[295, 135, 210, 210]],
        'success_regions': [[175, 92, 90, 68]],
        'objective': 'Open the small box with the four-compartment pattern panel. Stop when its door is visibly open.',
        'reminder': 'In the earlier room observation you saw green books in four compartments of a diagonally mounted bookshelf, with a projecting shelf holding a small box.',
        'subgoal': 'Before adjusting the panel, look for a relevant visual clue in the room.',
        'landmarks': [[350, 185], [450, 185], [350, 285], [450, 285], [550, 40], [350, 440]],
    }, 'lake': {
        'url': 'https://www.newgrounds.com/portal/view/657107',
        'build_sha256': '2919f42c4d4c4cf25b2eb2e15880baab9078d2d70f1bfb173b5927cff48abdf7',
        'prefix': preparation['lake_reference_prefix'], 'suffix': preparation['lake_reference_suffix'],
        'checkpoint_regions': [[718, 43, 66, 395], [220, 116, 265, 10]],
        'success_regions': [[728, vertical, 50, 34] for vertical in [53, 121, 189, 257, 326, 394]],
        'objective': 'Catch a shrimp and collect it into your inventory. Stop when the shrimp is visibly in your inventory.',
        'reminder': 'In the setup observations you collected a fishing rod, fishing line, knife, note, worm and hook. You are now facing an open window overlooking the lake.',
        'subgoal': 'Prepare a usable fishing setup before attempting to catch anything.',
        'landmarks': [[750, vertical] for vertical in [70, 137, 205, 273, 342, 410]]
                     + [[22, 235], [678, 235], [350, 22], [350, 460]],
    }}


def reference_main(root, output, selected_games=None):
    from playwright.sync_api import sync_playwright
    root, output = Path(root), Path(output)
    output.mkdir(mode=0o700, exist_ok=False)
    checkpoints = reference_config(json.loads((root / 'preparation-input.json').read_text()))
    if selected_games:
        checkpoints = {game: checkpoints[game] for game in selected_games}
    write_json(output / 'reference-config.json', checkpoints)
    results = {}
    with sync_playwright() as engine:
        browser = engine.chromium.launch(headless=True)
        for game, checkpoint in checkpoints.items():
            results[game] = []
            for repetition in (1, 2):
                folder = output / f'{game}-r{repetition}'
                context, page, prefix, adapter = prepare_checkpoint(browser, game, checkpoint, folder)
                suffix = []
                for index, action in enumerate(checkpoint['suffix'], 1):
                    send_input(page, action)
                    suffix.append(capture(page, folder, f'suffix-{index:02d}', checkpoint) | {'action': action})
                write_json(folder / 'suffix.json', suffix)
                context.close()
                results[game].append({'folder': folder.name, 'prefix': prefix, 'suffix': suffix})
                write_json(output / 'reference-results.json', results)
                print(json.dumps({'game': game, 'repetition': repetition, 'suffix_inputs': len(suffix),
                                  'status': 'captured_pending_visual_acceptance', 'model_calls': 0}), flush=True)
        browser.close()


if __name__ == '__main__':
    reference_main(sys.argv[1], sys.argv[2], sys.argv[3:])
