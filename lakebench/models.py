"""Model registry: pins a model to the provider route it was evaluated on.

The provider is pinned deliberately. OpenRouter routes the same model to
different serving stacks, and a benchmark result is only reproducible if the
route is fixed. An intentional new route requires both --provider-only and
--allow-provider-override in the high-level CLI; record it as a new condition.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Model:
    key: str
    model_id: str
    provider_only: str
    effort: str = 'low'
    note: str = ''


MODELS = {
    'deepseek': Model('deepseek', 'deepseek/deepseek-v4.1-flash', 'deepinfra/fp8'),
    'qwen': Model('qwen', 'qwen/qwen3.8-27b', 'deepinfra/bf16'),
    'astra': Model('astra', 'openai/gpt-6-astra', 'openai'),
    'opus': Model('opus', 'anthropic/claude-opus-5.5', 'anthropic'),
}


@dataclass(frozen=True)
class Judge:
    """A process-judge route, kept separate from the player-model registry."""
    key: str
    model_id: str
    provider_only: str
    effort: str | None = 'low'
    schema_profile: str = 'full'
    temperature: float | None = 0
    max_output_tokens: int = 16384
    max_images_per_request: int = 32
    expected_returned_models: tuple = ()


JUDGES = {
    'gemini': Judge(
        key='gemini', model_id='google/gemini-3.8-flash', provider_only='google-ai-studio',
        effort='low', schema_profile='gemini_subset_v1', temperature=1,
        expected_returned_models=('google/gemini-3.8-flash',
                                  'google/gemini-3.8-flash-20260902')),
}
DEFAULT_JUDGE = 'gemini'


def lookup(key):
    try:
        return MODELS[key]
    except KeyError:
        raise ValueError(f'Unknown model {key!r}. Available: {", ".join(sorted(MODELS))}') from None


def lookup_judge(key=None):
    """Resolve a judge key, a registered model ID, or the default judge."""
    key = key or DEFAULT_JUDGE
    if isinstance(key, Judge):
        return key
    if key in JUDGES:
        return JUDGES[key]
    for judge in JUDGES.values():
        if key == judge.model_id:
            return judge
    raise ValueError(
        f'Unknown judge {key!r}. Available keys: {", ".join(sorted(JUDGES))}; '
        f'model IDs: {", ".join(sorted(judge.model_id for judge in JUDGES.values()))}')
