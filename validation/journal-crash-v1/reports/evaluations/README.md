# Evaluator-only result records

These are copies of the reviewed annotations, metric outputs, and integrity
audits for the eight original v3 trajectories and the separate cumulative Arles
recovery. They contain no game binaries, screenshots, browser storage, raw model
responses, credentials, or private filesystem paths. They must never be provided
to the player model. Original interrupted-prefix records remain unchanged.

Annotation bytes are preserved so their SHA-256 digests match the metric and
result-table references. The recovery annotation covers 1,000 cumulative
decisions, whereas its segment audit covers only the 501 newly returned
decisions; the original 499-decision segment has its own audit and annotations.

These files alone do not let a reader independently confirm screenshot meaning.
Authorized access to the private image/trajectory artifacts is necessary for
semantic re-review and scorer reproduction. Hash checks establish file identity,
not whether an assistant-assisted reviewer assigned the right milestone.

To reproduce a score using authorized exports, run `python -m lakebench.metrics`
with the appropriate exported run, its annotation file, the versioned rubric,
and `--budget 1000`. For the recovered trajectory also pass `--artifact-root`
pointing to the common `TRIAL/RUN` export root. Choose a new output filename;
the scorer will not overwrite a prior evaluation.
