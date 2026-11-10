"""Build deterministic per-milestone detectors from reference frames (fixed regions).

No search: each milestone declares one probe region. The template is derived from
the reference positive frame; separation is measured against many negatives and
look-alike frames. Emits a detector spec compatible with
`lakebench.outcome_detectors`.

Usage:
  python scripts/build_milestone_detectors.py --input spec.json --output det.json --report rep.json
"""
import argparse, json
from io import BytesIO
from pathlib import Path
from PIL import Image

GRID=(10,7); LEN=210; CROP=(800,480); FLOOR=LEN*255*0.02
METHOD="10x7-box-rgb-white-contrast-normalized-l1-v1"

def vec(png, box):
    with Image.open(BytesIO(png)) as s:
        im=s.convert("RGB")
        if im.size!=CROP: raise ValueError(f"expected {CROP}, got {im.size}")
        x,y,w,h=box
        return list(im.crop((x,y,x+w,y+h)).resize(GRID, Image.Resampling.BOX).tobytes())

def dist(a,b):
    return sum(abs(p-q) for p,q in zip(a,b))/max(sum(255-v for v in b),FLOOR)

def read(run,step):
    if step=="final": return Path(run,"final.png").read_bytes()
    return Path(run,f"{int(step):04d}-after.png").read_bytes()

def read_many(refs):
    out=[]
    for s in refs:
        try: out.append((s,read(*s.split("|"))))
        except FileNotFoundError: pass
    return out

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input",type=Path,required=True)
    ap.add_argument("--output",type=Path,required=True)
    ap.add_argument("--report",type=Path,required=True)
    a=ap.parse_args()
    spec=json.loads(a.input.read_text())
    milestones,examples,report=[],{},{"game":spec["game"],"milestones":{}}
    for m in spec["milestones"]:
        box=m["region"]; pos=read_many(m["positive"]); neg=read_many(m.get("negative",[])); look=read_many(m.get("look_alike",[]))
        if not pos: raise SystemExit(f"{m['id']}: no positives")
        tpl=[vec(p,box) for _,p in pos]
        def dmin(png): return min(dist(vec(png,box),t) for t in tpl)
        pd=max(dmin(p) for _,p in pos)
        nd=min((dmin(n) for _,n in neg), default=1.0)
        ld=min((dmin(l) for _,l in look), default=1.0)
        sep=min(nd,ld)
        thr=round(min(0.90,max(0.05,(pd+sep)/2)),4)
        margin=sep-pd
        milestones.append({"id":m["id"],"regions":[list(box)],"templates":tpl,"threshold":thr,
                           "negative_validated":bool(neg),"validation":{"positive_max":round(pd,4),
                           "nearest_negative":round(nd,4),"nearest_look_alike":round(ld,4),"margin":round(margin,4)}})
        examples[m["id"]]={"positive":[{"ref":r,"distance":round(dmin(p),4)} for r,p in pos],
                           "negative":[{"ref":r,"distance":round(dmin(n),4)} for r,n in neg]}
        report["milestones"][m["id"]]={"region":list(box),"threshold":thr,"positive_max":round(pd,4),
            "nearest_neg":round(nd,4),"nearest_look":round(ld,4),"margin":round(margin,4),"separates":margin>0}
    det={"schema_version":1,"id":f"lakebench-outcome-{spec['game']}-milestones-v1","version":"1.0.0",
         "game":spec["game"],"rubric_id":spec["rubric_id"],"rubric_version":spec["rubric_version"],
         "feature":METHOD,"status":"built-from-reference",
         "method":"Deterministic pixel predicate over hash-verified after-frames; template from the completed reference playthrough; threshold midway between positive max and nearest negative.",
         "milestones":milestones,"completion":None,"examples":examples}
    a.output.write_text(json.dumps(det,indent=2)+"\n")
    report["separating"]=sum(1 for v in report["milestones"].values() if v["separates"]); report["total"]=len(milestones)
    a.report.write_text(json.dumps(report,indent=2)+"\n")
    for k,v in report["milestones"].items():
        print(f"{k:24s} pos={v['positive_max']:.3f} neg={v['nearest_neg']:.3f} margin={v['margin']:+.3f} {'OK' if v['separates'] else 'FAIL'}")
    print(f"separating {report['separating']}/{report['total']}")

if __name__=="__main__":
    main()
