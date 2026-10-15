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


def _deny_unapproved_request(request):
    raise PermissionError('Paid model requests are disabled until the revised protocol and spending cap are explicitly approved')


def create_client(timeout=120, *, mock_transport=None):
    import httpx2
    from openai import OpenAI
    if mock_transport is not None and not isinstance(mock_transport, httpx2.MockTransport):
        raise ValueError('Only an offline MockTransport may be supplied while paid evaluation is locked')
    transport = mock_transport if mock_transport is not None else httpx2.MockTransport(_deny_unapproved_request)
    return OpenAI(api_key=os.environ["OPENROUTER_API_KEY"],
                  base_url="https://openrouter.ai/api/v1", timeout=timeout, max_retries=0,
                  http_client=httpx2.Client(transport=transport, timeout=timeout, trust_env=False))
