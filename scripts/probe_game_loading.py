"""Model-free loading diagnostics; keep output private and out of player context."""
import argparse
import json
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit, urlunsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lakebench.core import Action, execute
from lakebench.provenance import game_resource_record


def public_url(value):
    parts = urlsplit(value)
    return urlunsplit((parts.scheme, parts.hostname or '', parts.path, '', ''))


def diagnostic_text(value):
    return re.sub(r'https?://[^\s<>"\x27]+', lambda match: public_url(match.group()), str(value))[:3000]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url', required=True)
    parser.add_argument('--setup-log', type=Path, required=True)
    parser.add_argument('--setup-count', type=int, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if not 1 <= args.setup_count <= 12:
        parser.error('Use a bounded launch-only setup prefix')
    entries = [json.loads(line) for line in args.setup_log.read_text().splitlines()]
    if args.setup_count > len(entries):
        parser.error('Setup prefix exceeds recorded entries')
    actions = [Action.model_validate(entry['action']) for entry in entries[:args.setup_count]]
    if any(action.kind not in {'click', 'wait'} for action in actions):
        parser.error('This loading probe permits only recorded clicks and waits')
    args.output.mkdir(parents=True, exist_ok=False)
    result = {'mode':'model_free_loading_diagnostic', 'paid_calls':0,
        'url':public_url(args.url), 'console':[], 'page_errors':[],
        'requests_finished':[], 'requests_failed':[], 'responses':[], 'game_resources':[]}
    responses = []
    from playwright.sync_api import sync_playwright
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            result['browser_version'] = browser.version
            context = browser.new_context(viewport={'width':1280, 'height':900}, device_scale_factor=1, locale='en-US')
            page = context.new_page()
            page.on('console', lambda message: result['console'].append({'type':message.type, 'text':diagnostic_text(message.text)}))
            page.on('pageerror', lambda error: result['page_errors'].append(diagnostic_text(error)))
            page.on('requestfinished', lambda request: result['requests_finished'].append(public_url(request.url)))
            page.on('requestfailed', lambda request: result['requests_failed'].append({'url':public_url(request.url), 'failure':diagnostic_text(request.failure)}))
            def response_received(response):
                result['responses'].append({'url':public_url(response.url), 'status':response.status})
                if urlsplit(response.url).path.lower().endswith('.swf'):
                    responses.append(response)
            page.on('response', response_received)
            page.goto(args.url, wait_until='domcontentloaded', timeout=60000)
            page.screenshot(path=str(args.output / 'setup-0000.png'))
            for index, action in enumerate(actions, 1):
                execute(page, action, {'x':0, 'y':0, 'width':1280, 'height':900})
                page.wait_for_timeout(1000)
                page.screenshot(path=str(args.output / f'setup-{index:04d}.png'))
            page.wait_for_timeout(5000)
            page.screenshot(path=str(args.output / 'settled.png'))
            for response in responses:
                record = game_resource_record(response)
                if record.get('hash_error'):
                    try:
                        response.body()
                    except Exception as error:
                        record['diagnostic_error'] = diagnostic_text(error)
                result['game_resources'].append(record)
            context.close()
            browser.close()
    except Exception as error:
        result['probe_error'] = diagnostic_text(error)
        raise
    finally:
        (args.output / 'diagnostics.json').write_text(json.dumps(result, indent=2) + '\n')


if __name__ == '__main__':
    main()
