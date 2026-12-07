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
    # Deterministic outcome-judge spec (per-milestone signals); '' until written.
    outcome_spec: str = ''


VIEWPORT = (1280, 900)
CROP = (240, 229, 800, 480)

# Launch steps are per game. The Newgrounds/Ruffle shell (launch the player,
# dismiss the hardware-acceleration notice) is shared, but the in-game path to
# the first playable scene differs per game, so each entry below is the sequence
# that was visually verified against that game's recorded start validation.
# `launch` must stop at, and never past, the declared first playable scene with
# empty inventory; anything after that is a measured decision.
NG_PREFIX = (
    ('wait', 5000),
    ('click', 647, 475),   # start the public player embed
    ('wait', 5000),
    ('click', 996, 251),   # dismiss the hardware-acceleration notice
)

# The Lake: exact sequence used by the verified Lake/Arles cells; do not change
# these coordinates without re-verifying, or those cells stop being comparable.
LAKE_LAUNCH = (
    ('wait', 5000),
    ('click', 646, 474),   # start the embed
    ('wait', 5000),
    ('click', 996, 250),   # dismiss the emulator notice
    ('click', 640, 600),   # continue from the splash screen
    ('click', 635, 560),   # play, from the title screen
    ('wait', 5000),
)

# Arles: same shell as The Lake in the verified build.
ARLES_LAUNCH = LAKE_LAUNCH

# The Mill: continue the splash, start a new game, then enter the only unlocked
# living-room selector start. The title/splash clicks differ from The Lake.
MILL_LAUNCH = NG_PREFIX + (
    ('wait', 2500),
    ('click', 638, 610),   # continue through the loader
    ('click', 640, 522),   # start a new game from the title screen
    ('wait', 2500),
    ('click', 620, 550),   # enter the unlocked living-room start
    ('wait', 2500),
)

# Theatre: continue the loader, then enter the game. The interactive elevator
# introduction that follows is the first playable scene and is left as a
# measured decision.
THEATRE_LAUNCH = NG_PREFIX + (
    ('click', 638, 623),   # continue through the loader
    ('click', 638, 498),   # enter the game from the title screen
    ('wait', 5000),
)

# Seasons: continue the loader, enter the fresh game, then select the unlocked
# Spring 1964 starting memory.
SEASONS_LAUNCH = NG_PREFIX + (
    ('wait', 2000),
    ('click', 638, 600),   # continue through the loader
    ('click', 640, 565),   # enter the fresh game from the title screen
    ('click', 455, 518),   # select the unlocked Spring 1964 starting memory
    ('wait', 2500),
)

# Backwards-compatible alias: the historical shared sequence is now The Lake's.
NG_LAUNCH = LAKE_LAUNCH

GAMES = {
    'the-lake': Game(
        key='the-lake', title='Cube Escape: The Lake',
        url='https://www.newgrounds.com/portal/view/657107',
        rubric='rubrics/core-five-v1-draft/the-lake.json',
        launch=LAKE_LAUNCH,
        build_sha256='2919f42c4d4c4cf25b2eb2e15880baab9078d2d70f1bfb173b5927cff48abdf7',
        reference_inputs=206,
        outcome_spec='rubrics/core-five-v1-draft/outcome-judge-the-lake.json'),
    'arles': Game(
        key='arles', title='Cube Escape: Arles',
        url='https://www.newgrounds.com/portal/view/659187',
        rubric='rubrics/core-five-v1-draft/arles.json',
        launch=ARLES_LAUNCH,
        build_sha256='4fc8d5516cc44550a23e3ab189faa619e4793b4e36f66924c69cfa4c6b6e1ea8',
        reference_inputs=428,
        outcome_spec='rubrics/core-five-v1-draft/outcome-judge-arles-v1.0.2.json'),
    'the-mill': Game(
        key='the-mill', title='Cube Escape: The Mill',
        url='https://www.newgrounds.com/portal/view/663439',
        rubric='rubrics/core-five-v1-draft/the-mill.json',
        launch=MILL_LAUNCH,
        build_sha256='5acbfde895e35d5d45585ea92d9bcfb0442c2b25a96344f91642670dd54709ef',
        reference_inputs=495,
        outcome_spec='rubrics/core-five-v1-draft/outcome-judge-the-mill-v1.0.2.json'),
    'theatre': Game(
        key='theatre', title='Cube Escape: Theatre',
        url='https://www.newgrounds.com/portal/view/673777',
        rubric='rubrics/core-five-v1-draft/theatre.json',
        launch=THEATRE_LAUNCH,
        build_sha256='02af46d0052860af0db01bba01201449ecf495e7ec5f8c52423f37e7a79eed04',
        reference_inputs=617,
        outcome_spec='rubrics/core-five-v1-draft/outcome-judge-theatre.json'),
    'seasons': Game(
        key='seasons', title='Cube Escape: Seasons',
        url='https://www.newgrounds.com/portal/view/657567',
        rubric='rubrics/core-five-v1-draft/seasons.json',
        launch=SEASONS_LAUNCH,
        build_sha256='1457ec865a668fc7161c80fac02195280cb415727b7c6942bc7b8cf8b865aa51',
        reference_inputs=781,
        outcome_spec='rubrics/core-five-v1-draft/outcome-judge-seasons.json'),
}


def lookup(key):
    try:
        return GAMES[key]
    except KeyError:
        raise ValueError(f'Unknown game {key!r}. Available: {", ".join(sorted(GAMES))}') from None
