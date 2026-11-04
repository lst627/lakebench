"""Offline outcome review for the diagnostic-32 pilot (no API calls, read-only)."""
import hashlib
import json
import sys
from pathlib import Path
from datetime import datetime, timezone

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from diagnostic32_images import evaluate_success

root = Path(sys.argv[1])
protocol = json.loads((root / "protocol.json").read_text())
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()

det = {}
for game, c in protocol["checkpoints"].items():
    raw = Path(c["detector_path"]).read_bytes()
    if hashlib.sha256(raw).hexdigest() != c["detector_sha256"]:
        raise SystemExit("detector template changed: " + game)
    det[game] = c

eps = []
for a in protocol["assignments"]:
    folder = root / "trials" / a["id"]
    e = dict(a, collected=(folder / "summary.json").exists())
    if not e["collected"]:
        e["phase"] = "not_collected"
        eps.append(e)
        continue
    game = a["game"]
    s = json.loads((folder / "summary.json").read_text())
    steps = [json.loads(l) for l in (folder / "steps.jsonl").read_text().splitlines() if l.strip()]
    bad, disagree, succ, assist, far = [], [], [], 0, 0.0
    for st in steps:
        for r in ("before", "after"):
            f = folder / st[r]
            if not f.exists() or sha(f) != st[r + "_sha256"]:
                bad.append([st["step"], r])
        if st.get("executed"):
            m = evaluate_success((folder / st["after"]).read_bytes(), det[game])
            if m["matched"] != st["local_detector"]["matched"]:
                disagree.append([st["step"], st["local_detector"]["matched"], m["matched"]])
            if m["matched"]:
                succ.append(st["step"])
        if st.get("execution_assistance"):
            assist += 1
            far = max(far, st["execution_assistance"]["distance"])
    last = steps[-1] if steps else None
    kind = (last.get("proposed_action") or {}).get("kind") if last else None
    claim = kind if kind in ("done", "blocked") else None
    e.update(phase=s["phase"], decisions=s["decisions_received"], inputs=s["actions_executed"],
             recorded_local_success=s.get("local_success"), steps=len(steps),
             hash_failures=bad, detector_disagreements=disagree,
             recomputed_success=bool(succ), first_success_step=min(succ) if succ else None,
             terminal_claim=claim, claim_supported=(bool(succ) if claim == "done" else None),
             execution_assistance_steps=assist,
             max_assistance_distance=round(far, 3) if assist else None,
             settled_usd=s.get("accounting", {}).get("settled_nano_usd", 0) / 1e9)
    q = folder / "requests" / "0000.json"
    if q.exists():
        st0 = json.loads(json.loads(q.read_text())["input"][1]["content"][0]["text"])
        c = a["condition"]
        if c == "baseline":
            e["intervention_active"] = "controlled_assistance" not in st0
        elif c in ("reminder", "subgoal"):
            e["intervention_active"] = st0.get("controlled_assistance") == det[game][c]
        else:
            e["intervention_active"] = "within 12 pixels" in (st0.get("controlled_assistance") or "")
    eps.append(e)

cells = {}
for e in eps:
    k = (e["game"], e["model"], e["condition"])
    c = cells.setdefault(k, dict(game=e["game"], model=e["model"], condition=e["condition"],
                                 assigned=0, collected=0, decisions=0, inputs=0,
                                 recomputed_successes=0, terminal_claims=0,
                                 unsupported_claims=0, execution_assistance_steps=0))
    c["assigned"] += 1
    if e["collected"]:
        c["collected"] += 1
        c["decisions"] += e["decisions"]
        c["inputs"] += e["inputs"]
        c["recomputed_successes"] += bool(e["recomputed_success"])
        if e["terminal_claim"] == "done":
            c["terminal_claims"] += 1
            c["unsupported_claims"] += not e["claim_supported"]
        c["execution_assistance_steps"] += e["execution_assistance_steps"]

out = dict(schema_version=1, id="diagnostic32-offline-outcome-review-v1",
           created_utc=datetime.now(timezone.utc).isoformat(),
           protocol_sha256=sha(root / "protocol.json"),
           method=("Offline recomputation of the frozen 10x7 BOX RGB success detectors from saved "
                   "after-frames, with before/after hash verification, terminal-claim review and "
                   "intervention-activation checks. No player or judge API call; no gameplay."),
           independent_adjudication=False, new_external_model_api_calls=0,
           success_validation=protocol["success_validation"],
           assigned_episodes=len(protocol["assignments"]),
           collected_episodes=sum(e["collected"] for e in eps), episodes=eps,
           cells=sorted(cells.values(), key=lambda c: (c["game"], c["model"], c["condition"])),
           totals=dict(decisions=sum(e.get("decisions", 0) for e in eps),
                       inputs=sum(e.get("inputs", 0) for e in eps),
                       hash_failures=sum(len(e.get("hash_failures", [])) for e in eps),
                       detector_disagreements=sum(len(e.get("detector_disagreements", [])) for e in eps),
                       recomputed_successes=sum(bool(e.get("recomputed_success")) for e in eps),
                       terminal_claims=sum(e.get("terminal_claim") == "done" for e in eps),
                       unsupported_claims=sum(e.get("terminal_claim") == "done" and e.get("claim_supported") is False for e in eps)))
Path(sys.argv[2]).write_text(json.dumps(out, indent=2) + "\n")
print(json.dumps(out["totals"]))
