Vendored, unmodified model-side harness files from Paradigm 3 Institute's
[Sinking Star repository](https://github.com/paradigm-3-institute/sinking-star)
at commit `01f66eb02b8a4c11646debbf4c1e717116a03cc1`:

- `src/ootss/agent/conversation.py`
- `src/ootss/agent/providers.py`

The upstream MIT license is reproduced in `LICENSE`. LakeBench's browser-game
boundary is in `lakebench/sinking_star_adapter.py`; it does not modify these
upstream files. The native-game `episode.py`, `prompt.py`, and `tools.py` cannot
operate a point-and-click browser game unchanged, so they are not vendored.

The active `paradigm3` harness uses upstream `ResponsesConversation` and
`ResponsesClient`, with a browser-specific prompt and `act` tool. OpenRouter
uses [automatic Responses compaction](https://www.openrouter.ai/docs/api_reference/responses/compaction)
instead of upstream `compaction_trigger`: the returned compaction item replaces
the earlier input history, and the route is pinned so the same provider can
read it on the next turn. This is a provider adaptation, not byte-identical
compaction behavior: the upstream 64,000-token recent-turn retention rule is
not applied after OpenRouter compacts. Upstream defaults of 175,000 trigger
tokens and 1,000,000 weighted episode tokens are retained.
