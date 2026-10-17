"""Model-free author-build and first-scene checks; never solves a puzzle."""
import argparse
import json
from pathlib import Path
from types import SimpleNamespace

from playwright.sync_api import sync_playwright

from flashadventure_environment import AuthorEmbed, SLUGS


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    options = parser.parse_args()
    options.output.mkdir(mode=0o700, parents=True)
    args = SimpleNamespace(width=1280, height=900, crop=[240, 229, 800, 480])
    accepted = []
    with sync_playwright() as engine:
        browser = engine.chromium.launch(headless=True)
        for game in SLUGS:
            folder = options.output / game
            folder.mkdir(mode=0o700)
            adapter = AuthorEmbed(game)
            context = browser.new_context(viewport={'width': 1280, 'height': 900}, device_scale_factor=1, locale='en-US')
            page = context.new_page()
            adapter.attach(page, folder, args)
            response = page.goto('https://masasgames.com/' + SLUGS[game], wait_until='domcontentloaded', timeout=60000)
            try:
                if response is None or response.status != 200:
                    raise ValueError('Author page did not load successfully')
                adapter.arrange(page, folder, args)
                page.wait_for_timeout(5000)
                crop = dict(zip(('x', 'y', 'width', 'height'), args.crop))
                page.screenshot(path=str(folder / 'title.png'), clip=crop)
                controls = [(605, 390)] if game == 'computer-office-escape' else [(195, 356), (655, 444)]
                with (folder / 'setup.jsonl').open('x') as output:
                    for index, (horizontal, vertical) in enumerate(controls, 1):
                        page.mouse.click(horizontal + 240, vertical + 229, delay=100)
                        page.wait_for_timeout(1500)
                        image = f'setup-{index:02d}.png'
                        page.screenshot(path=str(folder / image), clip=crop)
                        output.write(json.dumps({'phase': 'launch_only_not_model_gameplay', 'kind': 'click',
                            'crop_x': horizontal, 'crop_y': vertical, 'after': image}) + '\n')
                page.wait_for_timeout(1500)
                page.screenshot(path=str(folder / 'initial-scene.png'), clip=crop)
                context.storage_state(path=str(folder / 'initial-storage.json'), indexed_db=True)
                evidence = adapter.write(folder)
                summary = {'game': game, 'url': page.url, 'http_status': response.status,
                    'browser_version': browser.version, 'build_sha256': evidence['build_sha256'],
                    'resource_count': len(evidence['resources']), 'crop': args.crop,
                    'iframe_rectangle': evidence['embed_rectangle'], 'source': str(folder.resolve()),
                    'storage_bytes': (folder / 'initial-storage.json').stat().st_size,
                    'paid_calls': 0, 'visual_acceptance_pending': True}
                (folder / 'readiness.json').write_text(json.dumps(summary, indent=2) + '\n')
                accepted.append(summary)
                print(json.dumps(summary), flush=True)
            finally:
                page.screenshot(path=str(folder / 'full-page.png'))
                context.close()
        browser.close()
    (options.output / 'catalog.json').write_text(json.dumps(accepted, indent=2) + '\n')


if __name__ == '__main__':
    main()
