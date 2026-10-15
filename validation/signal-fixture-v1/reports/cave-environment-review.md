# The Cave environment acceptance

Status: model-free investigation; not an accepted controlled-trial environment.
The approved game remains in the roster. No player-model calls are involved.

## Reproduced baseline

Job `41755175` completed in 58 seconds with exit `0:0` on 2 CPUs and 8 GB,
using the same runtime and a fresh browser. It replayed only the first six
recorded launch actions. Its settled screenshot reproduced the blank title
labels. Private evidence is under
`runs/protocol-v4-preflight/v4-cave-loading-diagnostic/`.

The browser explicitly reported CORS blocking the public translation XML at
`https://www.cubeescape.com/lang/cave-translations.xml` for the embedded
`uploads.ungrounded.net` origin. A promotional image also failed that check.
Thus there is a concrete failed translation dependency, not evidence of model
inability to read the screen. Whether restoring that dependency resolves the
labels is being tested separately.

The SWF response-body error states that its content was evicted from the browser
inspector cache. Merely delaying hashing until the page settled did not fix it.
The original trace still has no verified loaded-build hash.

## Candidate repair comparison

The operator-only probe optionally captures the exact SWF response before
fulfilling that request, preserving the body and headers. This avoids claiming
that a later independent download is what an earlier browser executed.

The second condition additionally relays one exact public translation URL,
preserving its bytes while adding origin permission only for the embedded game
host. Redirects, non-200 responses and HTML substitutes are refused. No browser
security flags are disabled. No game code, puzzle content or hints are altered
or supplied to a model. Asset bytes are not written into the source package.

These are changed diagnostic conditions, not equivalent retries or a silently
adopted evaluation setting. The approved final protocol must identify any repair,
its precise scope, asset hashes, browser/runtime, and repeatability evidence.
A repaired title alone will not prove full-game fidelity or completion.

## Comparison outcome

Job `41755922` completed in 90 seconds with exit `0:0`. Its two fresh-browser
conditions are preserved under `runs/protocol-v4-preflight/v4-cave-loading-capture/`
and `runs/protocol-v4-preflight/v4-cave-loading-relay/`.

The translation relay delivered the public XML successfully (75,655 bytes,
root `language`, SHA-256
`442b798f3e7204fa04685e35048be865d5862bcde5bb8552bc089c3c82f60980`).
The translation request no longer appears among failed requests. **The settled
title still has blank labels**, as directly inspected. Therefore restoring this
network dependency alone is insufficient; do not claim the rendering is fixed
or that CORS was the sole cause. The promotional-image request still failed.

The requested SWF-capture route did not fire in either condition, so neither
establishes the loaded-build hash. The local probe now accommodates a cache
query on that exact SWF origin/path and rejects a requested-but-unobserved relay
as an unverified condition. That correction passed seven targeted unit tests
but has not yet been rerun on Cluster. The earlier comparison script remains
preserved remotely. Next: rerun the corrected capture and inspect translation
initialization/structure or an authorized first-party rendering path; do not
change or invent game translations to make the screen appear to work.

## Corrected capture

The corrected, anchored matcher was exercised in job `41757346`, which completed
in 45 seconds with exit `0:0`. Both requested relays were actually observed.
The delivered SWF was 24,365,685 bytes with SHA-256
`926ef428cd17591aba17ceba5d1f3761d4bdfe012ffb53df0f1114585c3dd907`.
Its body was not modified. This is provenance for this new diagnostic only.
The translation hash matches the preceding relay condition; its structure has
`TRANSLATION` children with language-specific child tags including `ENGLISH`.

The final screenshot shows the introductory Continue screen, not the title.
Buffering the SWF before delivery changed loading timing, so this run cannot
answer whether title labels render correctly. Job `41758353` repeats the
diagnostic with additional explicit launch waits and a Continue click. This is
a changed launch sequence, not a claimed equivalent continuation.

## Settled title verification

Job `41758353` completed in 66 seconds with exit `0:0`. Both relayed resources
have the same hashes as the corrected capture above. The inspected
`runs/protocol-v4-preflight/v4-cave-loading-settled/setup-0007.png` shows the title
after the extra wait, with labels still blank. The subsequent Continue-position
click instead opened an in-game promotional overlay, so the final `settled.png`
is not the title evidence. No external link was selected and no puzzle action
occurred. This illustrates why a blind launch replay cannot itself certify the
starting state; retain operator visual checks.

The translation XML was delivered, contained an `ENGLISH` branch, and produced
no failed translation request. The promotional image still failed CORS. The
remaining text-rendering/initialization cause is unresolved. Do not add fabricated
translations or treat this candidate relay as an accepted environment repair.
The two successful SWF captures establish a candidate build fingerprint only;
the original manual trace remains unmodified and its missing hash unrepaired.
