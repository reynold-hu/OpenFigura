"""Summarize a completed 96-frame design trial; never grants delivery approval."""
import json
import sys
from pathlib import Path
from openfigura.core.task import Task, sha256_file
from openfigura.core.ops.design import read_lock, require_design


def summarize(root):
    task = Task.open(root/"character")
    baseline = read_lock(task)
    require_design(task,"model-refined-transferred.glb")
    motion = root/"motion"
    contacts = json.loads((motion/"controls.json").read_text())["contacts"]
    arms = json.loads((motion/"arms.json").read_text())["frames"]
    strain = json.loads((motion/"strain.json").read_text())
    if [row[0] for row in strain] != list(range(1,97)):
        raise ValueError("Incomplete timeline")
    frames = {}
    for f,count,_ in strain:
        hand,legs = contacts[str(f)]
        left,right,both = arms[str(f)]
        frames[f] = dict(hand=hand,legs=legs,arms=left+right,between_arms=both,severe=count)
    flagged = {name:sum(row[name]>0 for row in frames.values()) for name in frames[1]}
    result = dict(status="rejected" if any(flagged.values()) else "review",
                  reference_iou=baseline["scores"]["full"]["iou"],visual_approval="pending",
                  frames=frames,flagged_frames=flagged,
                  hashes={str(p.relative_to(root)):sha256_file(p) for p in (
                      task.root/"input/input.png",task.artifact("model-refined.glb"),
                      motion/"motion.blend",root/"preview/review.blend",root/"generated.png")})
    with (root/"verdict.json").open("x") as file:
        json.dump(result,file,indent=2)
    task.record("motion_review",{k:v for k,v in result.items() if k!="frames"})
    print(result["status"],flagged)


if __name__=="__main__":
    summarize(Path(sys.argv[-1]))
