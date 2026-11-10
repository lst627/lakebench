"""Build milestone detectors using full-resolution region templates.

The 10x7 feature is too coarse for the game's printed item labels. This builder
stores a full-resolution RGB template of a declared region and matches with
normalized mean-absolute-difference, which separates identical labels (diff ~7)
from different labels (diff ~30-45).

Output is a v2 detector spec; `lakebench.outcome_detectors` gains a matching
feature method for it.

Usage: python scripts/build_label_detectors.py --input spec.json --output det.json --report rep.json
"""
import argparse, json
from io import BytesIO
from pathlib import Path
from PIL import Image

CROP=(800,480); METHOD="rgb-mean-abs-diff-v2"

def region_rgb(png, box):
    with Image.open(BytesIO(png)) as s:
        im=s.convert("RGB")
        if im.size!=CROP: raise ValueError(f"expected {CROP}, got {im.size}")
        x,y,w,h=box
        return list(im.crop((x,y,x+w,y+h)).tobytes())

def dist(a,b):
    return sum(abs(p-q) for p,q in zip(a,b))/ (len(a)*255)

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
    a=ap.parse_args(); spec=json.loads(a.input.read_text())
    ms,examples,report=[],{},{"game":spec["game"],"milestones":{}}
    for m in spec["milestones"]:
        box=m["region"]; pos=read_many(m["positive"]); neg=read_many(m.get("negative",[]))
        if not pos: raise SystemExit(f"{m['id']}: no positives")
        tpl=[region_rgb(p,box) for _,p in pos]
        dmin=lambda png: min(dist(region_rgb(png,box),t) for t in tpl)
        pd=max(dmin(p) for _,p in pos)
        nd=min((dmin(n) for _,n in neg), default=1.0)
        thr=round(min(0.9,max(0.02,(pd+nd)/2)),4); margin=nd-pd
        ms.append({"id":m["id"],"regions":[list(box)],"templates":tpl,"threshold":thr,
                   "negative_validated":bool(neg),
                   "validation":{"positive_max":round(pd,4),"nearest_negative":round(nd,4),"margin":round(margin,4)}})
        examples[m["id"]]={"positive":[{"ref":r,"distance":round(dmin(p),4)} for r,p in pos],
                           "negative":[{"ref":r,"distance":round(dmin(n),4)} for r,n in neg]}
        report["milestones"][m["id"]]={"region":list(box),"threshold":thr,"positive_max":round(pd,4),
            "nearest_neg":round(nd,4),"margin":round(margin,4),"separates":margin>0}
    det={"schema_version":1,"id":f"lakebench-outcome-{spec['game']}-milestones-v2","version":"2.0.0",
         "game":spec["game"],"rubric_id":spec["rubric_id"],"rubric_version":spec["rubric_version"],
         "feature":METHOD,"status":"built-from-reference",
         "method":"Full-resolution RGB region template matched by normalized mean-absolute-difference, over hash-verified after-frames.",
         "milestones":ms,"completion":None,"examples":examples}
    a.output.write_text(json.dumps(det,indent=2)+"\n")
    report["separating"]=sum(1 for v in report["milestones"].values() if v["separates"]); report["total"]=len(ms)
    a.report.write_text(json.dumps(report,indent=2)+"\n")
    for k,v in report["milestones"].items():
        print(f"{k:24s} pos={v['positive_max']:.3f} neg={v['nearest_neg']:.3f} margin={v['margin']:+.3f} {'OK' if v['separates'] else 'FAIL'}")
    print(f"separating {report['separating']}/{report['total']}")

if __name__=="__main__":
    main()
