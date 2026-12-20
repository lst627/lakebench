"""Read a recorded run's ancestry without importing the browser runner."""

import json
from pathlib import Path


def resume_sources(source, artifact_root=None):
    """Return the original run followed by its continuations, rejecting cycles."""
    chain, seen = [], set()
    while source:
        source = Path(source).resolve()
        if source in seen:
            raise ValueError("Cycle in resume ancestry")
        seen.add(source)
        config = json.loads((source / "config.json").read_text())
        chain.append((source, config))
        source = config.get("resume_run")
        if source and artifact_root is not None:
            original = Path(source)
            root = Path(artifact_root).resolve()
            if original.name in {'', '.', '..'} or original.parent.name in {'', '.', '..'}:
                raise ValueError('Invalid relocated ancestor identity')
            source = (root / original.parent.name / original.name).resolve()
            if not source.is_relative_to(root) or source.name != original.name or source.parent.name != original.parent.name:
                raise ValueError('Relocated ancestor escapes its declared identity/root')
    return list(reversed(chain))
