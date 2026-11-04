"""Game registry: the one place a game's URL, crop and launch steps live.

Adding a game means adding one entry here. Rollout, grading and diagnosis all
look the game up by key, so nothing downstream needs to know about it.
"""
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Game:
    key: str
    title: str
    url: str
    rubric: str
    # Launch sequence, run in the setup phase before the model sees anything.
    # Coordinates are viewport pixels (1280x900). These only get the page into
    # the first playable scene; they never solve a puzzle.
    launch: tuple = ()
    # Confirmed build identity of the game resource, when known.
    build_sha256: str = ''
    reference_inputs: int = 0


VIEWPORT = (1280, 900)
CROP = (240, 229, 800, 480)

# Shared launch steps for the Newgrounds-hosted Cube Escape builds.
NG_LAUNCH = (
    ('wait', 5000),
    ('click', 646, 474),   # start the embed
    ('wait', 5000),
    ('click', 996, 250),   # dismiss the emulator notice
    ('click', 640, 600),   # continue from the splash screen
    ('click', 635, 560),   # play, from the title screen
    ('wait', 5000),
)

GAMES = {
    'the-lake': Game(
        key='the-lake', title='Cube Escape: The Lake',
        url='https://www.newgrounds.com/portal/view/657107',
        rubric='rubrics/core-five-v1-draft/the-lake.json',
        launch=NG_LAUNCH,
        build_sha256='2919f42c4d4c4cf25b2eb2e15880baab9078d2d70f1bfb173b5927cff48abdf7',
        reference_inputs=206),
    'arles': Game(
        key='arles', title='Cube Escape: Arles',
        url='https://www.newgrounds.com/portal/view/659187',
        rubric='rubrics/core-five-v1-draft/arles.json',
        launch=NG_LAUNCH,
        build_sha256='4fc8d5516cc44550a23e3ab189faa619e4793b4e36f66924c69cfa4c6b6e1ea8',
        reference_inputs=428),
}


def lookup(key):
    try:
        return GAMES[key]
    except KeyError:
        raise ValueError(f'Unknown game {key!r}. Available: {", ".join(sorted(GAMES))}') from None
