"""Load only the authorized API credential; never execute .env as shell code."""
import os
from pathlib import Path
import shlex


def load_api_key(path):
    if os.environ.get("OPENROUTER_API_KEY"):
        return
    file = Path(path)
    if not file.is_file():
        return
    for line in file.read_text().splitlines():
        line = line.strip()
        if line.startswith("export "):
            line = line[7:].lstrip()
        key, separator, value = line.partition("=")
        if not separator or key.strip() != "OPENROUTER_API_KEY":
            continue
        try:
            parts = shlex.split(value, comments=True, posix=True)
        except ValueError:
            raise ValueError("Invalid quoting for OPENROUTER_API_KEY in the env file") from None
        if len(parts) != 1 or not parts[0]:
            raise ValueError("OPENROUTER_API_KEY must be a nonempty single-line value")
        os.environ["OPENROUTER_API_KEY"] = parts[0]
        return


def create_client(timeout=120, *, mock_transport=None):
    """Build an OpenRouter client.

    Passing ``mock_transport`` gives a fully offline client for tests. Without
    it, the client is live: the caller has supplied an API key, which is the
    authorization for its own spend. Supply ``--estimated-cost-budget`` on the
    command line if you want a spend ceiling.
    """
    import httpx2
    from openai import OpenAI
    if mock_transport is not None and not isinstance(mock_transport, httpx2.MockTransport):
        raise ValueError('Only an offline MockTransport may be supplied for offline runs')
    if mock_transport is not None:
        transport = mock_transport
    else:
        key = os.environ.get('OPENROUTER_API_KEY')
        if not key:
            raise PermissionError(
                'No OPENROUTER_API_KEY. Put it in .env or export it before a paid run.')
        transport = httpx2.HTTPTransport()
    return OpenAI(api_key=os.environ["OPENROUTER_API_KEY"],
                  base_url="https://openrouter.ai/api/v1", timeout=timeout, max_retries=0,
                  http_client=httpx2.Client(transport=transport, timeout=timeout, trust_env=False))
