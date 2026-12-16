"""Run the multimodal agent on an explicitly trusted isolated local worker."""
import argparse
import json
from agent.provider import ChatProvider
from agent.loop import run

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("brief")
    p.add_argument("--model",required=True)
    p.add_argument("--critic-model")
    p.add_argument("--reference",action="append",default=[])
    p.add_argument("--motion",action="store_true")
    p.add_argument("--max-actions",type=int,default=8)
    p.add_argument("--resolution",type=int,default=384)
    p.add_argument("--min-score",type=float,default=8)
    a=p.parse_args()
    result=run(a.brief,ChatProvider(a.model),ChatProvider(a.critic_model or a.model),
               a.reference,motion=a.motion,max_actions=a.max_actions,
               resolution=a.resolution,min_score=a.min_score)
    print(json.dumps({k:v for k,v in result.items() if k!="actions"},indent=2))
    return 0 if result["status"]=="candidate_for_human_review" else 1

if __name__=="__main__":
    raise SystemExit(main())
