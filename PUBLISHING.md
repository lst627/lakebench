# Publication checklist

For a new release or visibility change, obtain owner approval before publication.
This checklist does not supersede an existing public repository. No game
executable, SWF, paid asset, credential, private SSH skill,
browser profile, or raw browser storage belongs in the source release.

## Include

- Harness source, dependency pins, tests, synthetic fixture, and CLI documentation.
- Versioned evaluator-only rubric definitions and the scoring protocol.
- Game URLs and explicit launch/playability limitations, not copies of the games.
- Experiment specifications, prompt conditions, and a model/provider provenance table.
- Reviewed results with uncertainty, budget, costs, failures, and recovery history.
- Source-package hashes and container/runtime version or digest metadata.

## Exclude or review separately

- `.env*`, `.secrets/`, `.runtime/`, `.browsers/`, `.venv/`, and credential caches.
- Raw `runs/` contents, personal remote paths, account names, job logs, and browser storage.
- Screenshot/video artifacts: distribute only after a separate rights/privacy review;
  a reproducible source release can link to authorized artifacts instead.
- Third-party walkthrough content: retain concise original milestone descriptions
  and source attribution, not copied walkthrough prose or images.

## Release gates

1. Run the full fixture/unit suite and at least one remote end-to-end smoke test.
2. Verify that no player request contains a rubric, annotation, walkthrough, or secret.
3. Audit the exact staged file list and scan for credential patterns; `.gitignore`
   alone is not a secret audit.
4. Keep interrupted and incompatible runs visible in the result manifest.
5. Mark pilot rubrics and unverified game endings accurately; do not claim full
   compatibility from a title-screen screenshot.
6. Have the owner choose a source license and approve repository visibility.
7. Obtain owner authorization before a new release or repository visibility change.

This checklist is a release procedure, not a legal determination about assets.

Create an owner-review archive without publishing:

```bash
python3 scripts/package_source.py --output dist/lakebench-source.tar.gz
```

The packager uses an explicit source allowlist, rejects symlinks and credential
matches, strips filesystem ownership/timestamps, and writes a hash/file audit.
It excludes raw runs and media and never grants publication authorization. Keep
the audit with the archive and inspect it before any upload.
