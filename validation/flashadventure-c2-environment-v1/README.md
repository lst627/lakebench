# FlashAdventure environment overlay

This overlay adds only author-embed presentation and build checks to the frozen
`collection-c2-20261015` player. The unchanged C2 modules are imported from that
snapshot; its original files are not edited. The runner forwards an optional
environment adapter through both entry points, attaches it before navigation,
arranges the existing iframe before setup, and checks geometry before each turn.

The overlay does not change the system prompt, action schema, memory, history,
reasoning settings, retry policy, decision accounting, or terminal behavior.
It does not inspect puzzle state, inject solutions, or modify game logic.
The 800×480 observation contains the complete author embed with opaque
letterboxing and the original game aspect ratio.

Use `scripts/launch_flashadventure.py` with the frozen
`experiments/flashadventure-c3-pilot-1000.json`, its separately bound private
approval, and the original campaign ledger. Paid dispatch requires a Cluster job,
accepted build/browser hashes, and operator-reviewed fresh starting screenshots.
This entry point deliberately refuses an already-attempted cell: it is not a
generic recovery command. Never restart a completed or genuine no-action terminal.

`tests/test_flashadventure_comparator.py` checks reverse-diff parity with C2,
the actual imported system-prompt hash, rejected setting changes, source/build
hashes, and a real offline browser run through every adapter hook. Six tests pass.
An initial missing adapter argument was caught before any paid call; its server
snapshot and zero-attempt ledger backup remain preserved. The revised binding
retains the same four original pools and caps rather than creating new funds.

Launch controls must run on the allocated node using `srun --jobid=… --overlap`.
A FIFO in shared storage is **not** a cross-node message channel. Send one
nonblocking control message, verify its screenshot/log acknowledgment, then
proceed. Operator setup contains only language/New controls and loading waits;
all measured puzzle actions come from the blind player.
