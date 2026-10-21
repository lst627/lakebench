# Diagnostic pilot retry reconciliation — October 20, 2026

Checked on return to the task at **12:17 PDT**. Array **42066818** has terminal
accounting for all seven tasks; its last worker ended at **01:59:27 PDT**. The
retry wave is finished, but the assigned 32-episode pilot is **not fully collected**.
See the [aggregate](diagnostic32-retry-final-2026-10-20.json).

## Collection, not a model ranking

**30/32 terminal trajectories**, containing **2,461 returned decisions / 2,349
executed inputs**. Terminal reasons are 18 decision-budget stops, 11 unverified
completion claims and one local success. The sole previously assistant-reviewed
success remains DeepSeek + reminder, Office repetition 2, at 46 decisions/46
inputs. No new success or independent outcome adjudication was established here.

The retry collected five original Lake assignments; these are not new repetitions.
Only genuine terminal model episodes appear in this table:

| Model | Condition / repetition | Decisions / inputs | Terminal reason |
| --- | --- | ---: | --- |
| DeepSeek V4.1 Flash | Bounded execution r1 | 20 / 18 | Unverified completion claim |
| Qwen3.8-27B | Baseline r1 | 36 / 35 | Unverified completion claim |
| Qwen3.8-27B | Baseline r2 | 97 / 96 | Unverified completion claim |
| Qwen3.8-27B | Bounded execution r1 | 100 / 100 | Decision budget |
| Qwen3.8-27B | Bounded execution r2 | 100 / 100 | Decision budget |

**Two operationally blocked assignments remain outside model-result tables:**
DeepSeek/Lake reminder r1 and subgoal r2 each exhausted this wave's three setup
attempts. Their controller records are `setup_attempts_exhausted`; failed starts
remain archived rather than being mistaken for unsubmitted work. No additional
retry wave was submitted. These missing slots must not be scored as model failures.

All **30 terminal count reconciliations and terminal-image hashes pass**. All 25
pre-retry terminal-summary hashes remain unchanged. This is not full semantic
validation of the new traces. No completed/claimed-completed/budget-exhausted
episode may be restarted, extended or replaced by an older differently prompted run.

## Accounting and preservation

The original pilot ledger records **$3.323774643 settled, $0 in flight, $0
unresolved**, under the unchanged $40 guard and original 32 pools. Retry spending
was **$0.608964779**, included in that total. No funds, decision counters, prompts,
provider pins, model settings, screenshot checks or outcome thresholds were reset.

The original array-ID `squeue` query returned `Invalid job id specified` after
the jobs had left active scheduler records. This query failure is not itself
evidence of a stopped worker; the terminal accounting and saved records establish
the collection states. A successful user-queue query at **12:22 PDT** found no
matching tasks. The ledger independently confirms **zero API attempts** for each
of the two blocked slots. Both checks are recorded in the aggregate.

No gameplay, setup/recovery job or model/judge API call was launched by this
reconciliation. All eight full-game comparison episodes remain sealed.

## Where the resumed work starts

The [Lake inspection](lake-evidence-inspection-2026-10-20.md) is completed and its
250 original judge records were re-hashed locally after shutdown; all still
match the inspection checkpoint. GitHub contained no newer remote-only work.
The owner's last instruction was to inspect first and decide the evaluation
method later. Returning to the task does not silently decide a new scoring policy.

The next proposed step is a reproducible, offline correction pipeline using the
existing rubric: preserve original judgments, record evidence-linked amendments,
retain unsupported/unknown cases explicitly, validate every amendment and then
run the unchanged aggregation. That is a proposal, not an implemented correction
or a new paid-judge authorization. The new inspection command already provides
the verified worklist. Further manual inspection should target unresolved evidence,
not repeat the completed 121-window inspection wholesale.
