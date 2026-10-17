"""Position the author's existing game embed without changing the player interface."""
import hashlib
import json
import base64
from pathlib import Path
from urllib.parse import urlparse


PROFILE = 'flashadventure-author-embed-c2-observation-v1'
SLUGS = {'computer-office-escape': 'computerofficeescape',
         'geometric-room-escape': 'geometricroomescape'}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


class AuthorEmbed:
    profile = PROFILE

    def __init__(self, game):
        self.game = game
        self.slug = SLUGS[game]
        self.responses = {}
        self.finished = set()
        self.resources = {}
        self.placement = None

    def attach(self, page, folder, args):
        self.folder = Path(folder)
        self.network = page.context.new_cdp_session(page)
        self.network.send('Network.enable', {'maxTotalBufferSize': 536870912, 'maxResourceBufferSize': 268435456})

        def record(event):
            response = event['response']
            address = urlparse(response['url'])
            if (address.hostname == 'masasgames.com'
                    and address.path.startswith(('/' + self.slug + '/Build/', '/' + self.slug + '/TemplateData/'))):
                self.responses[event['requestId']] = response
        self.network.on('Network.responseReceived', record)
        self.network.on('Network.loadingFinished', lambda event: self.finished.add(event['requestId']))

    def arrange(self, page, folder, args):
        embed = page.locator('iframe[src*="' + self.slug + '/embed"]')
        embed.wait_for(state='attached', timeout=60000)
        embed.evaluate('''(element, crop) => {
            let ancestor = element.parentElement;
            while (ancestor) {
                for (const [name,value] of Object.entries({transform:'none',perspective:'none',filter:'none',contain:'none','will-change':'auto'})) {
                    ancestor.style.setProperty(name,value,'important');
                }
                ancestor = ancestor.parentElement;
            }
            const values = {position:'fixed',left:crop[0]+'px',top:crop[1]+'px',
                width:crop[2]+'px',height:crop[3]+'px',margin:'0',border:'0',
                maxWidth:'none',maxHeight:'none',background:'white',zIndex:'2147483647'};
            for (const [name,value] of Object.entries(values)) {
                element.style.setProperty(name.replace(/[A-Z]/g, letter => '-'+letter.toLowerCase()),value,'important');
            }
        }''', args.crop)
        frame = embed.element_handle().content_frame()
        if frame is None:
            raise ValueError('The author game frame is unavailable')
        frame.wait_for_url('https://masasgames.com/' + self.slug + '/embed', wait_until='domcontentloaded', timeout=60000)
        address = urlparse(frame.url)
        if address.hostname != 'masasgames.com' or address.path.rstrip('/') != '/' + self.slug + '/embed':
            raise ValueError('The game iframe differs from the observed author endpoint')
        frame.wait_for_function('() => Array.from(document.querySelectorAll("canvas")).some(canvas => canvas.width>100 && canvas.height>100)', timeout=120000)
        placement = embed.bounding_box()
        if placement is None or any(abs(placement[key] - value) > 1 for key, value in zip(('x', 'y', 'width', 'height'), args.crop)):
            raise ValueError('The complete game embed does not fit the fixed C2 crop: ' + str(placement))
        self.placement = placement
        self.embed = embed
        self.expected_crop = tuple(args.crop)
        self.frame = frame
        for _ in range(120):
            if any(identity in self.finished and '.unityweb' in response['url'] for identity, response in self.responses.items()):
                break
            page.wait_for_timeout(500)
        self.write(folder)

    def assert_layout(self):
        current = self.embed.bounding_box()
        if current is None or any(abs(current[key] - value) > 1 for key, value in zip(('x', 'y', 'width', 'height'), self.expected_crop)):
            raise ValueError('Game presentation moved outside the fixed observation crop')

    def write(self, folder):
        self.assert_layout()
        for identity, response in list(self.responses.items()):
            if identity not in self.finished:
                continue
            address = urlparse(response['url'])
            key = 'https://masasgames.com' + address.path
            if response['status'] != 200:
                raise ValueError('A required game resource did not return HTTP 200: ' + key)
            body = self.network.send('Network.getResponseBody', {'requestId': identity})
            content = base64.b64decode(body['body']) if body.get('base64Encoded') else body['body'].encode()
            record = {'url': key, 'sha256': hashlib.sha256(content).hexdigest(), 'bytes': len(content)}
            if key in self.resources and self.resources[key] != record:
                raise ValueError('A game resource changed during setup')
            self.resources[key] = record
        ordered = [self.resources[key] for key in sorted(self.resources)]
        if not ordered or not any('/Build/' in item['url'] and '.unityweb' in item['url'] for item in ordered):
            raise ValueError('The playable Unity build has not been recorded')
        evidence = {'profile': self.profile, 'game': self.game, 'author_page': 'https://masasgames.com/' + self.slug,
                    'embed_url': 'https://masasgames.com/' + self.slug + '/embed',
                    'embed_rectangle': self.placement, 'resources': ordered,
                    'build_sha256': hashlib.sha256(canonical(ordered)).hexdigest(),
                    'game_logic_modified': False, 'puzzle_state_read_or_modified': False,
                    'native_aspect_ratio_preserved': True}
        Path(folder, 'author-embed-environment.json').write_text(json.dumps(evidence, indent=2) + '\n')
        return evidence
