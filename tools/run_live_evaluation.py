"""Manual paid-model experiment. Fail closed if no model credential."""
import os
import sys
from pathlib import Path
import json

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from agent.provider import ChatProvider,image_part
from agent.loop import run

def main():
    if not os.environ.get("BLENDER_AGENT_API_KEY"):
        raise SystemExit("Configure repository secret BLENDER_AGENT_API_KEY before dispatch")
    if not os.environ.get("BLENDER_AGENT_ENDPOINT"):
        os.environ.pop("BLENDER_AGENT_ENDPOINT",None)
    model=os.environ["MODEL"].strip()
    critic=os.environ.get("CRITIC_MODEL","").strip() or model
    actions=int(os.environ["MAX_ACTIONS"])
    if not model or not 1<=actions<=8:
        raise SystemExit("Invalid model or action budget (1–8)")
    refs=[]
    ref=os.environ.get("REFERENCE","").strip()
    if ref:
        directory=(ROOT/"evaluation"/"references").resolve()
        p=(directory/ref).resolve()
        if not p.is_relative_to(directory) or not p.is_file():
            raise SystemExit("Reference must be an existing file within evaluation/references/")
        image_part(p)
        refs.append(p)
    result=run(os.environ["BRIEF"],ChatProvider(model),ChatProvider(critic),
               refs,motion=os.environ.get("MOTION","").lower()=="true",
               max_actions=actions,resolution=384)
    print(json.dumps({k:result.get(k) for k in ("status","session_id","best_revision","report_path","error")}))
    # A budget-exhausted result is valid experimental evidence, not a success claim.
    return 1 if result["status"] in ("agent_error","no_reviewed_candidate") else 0

if __name__=="__main__":
    raise SystemExit(main())
