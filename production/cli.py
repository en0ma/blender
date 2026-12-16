"""Run a production job from a JSON file."""
import argparse
import json
from pathlib import Path
from production.jobs import run_job
from production.spec import plan

def main():
    p=argparse.ArgumentParser()
    p.add_argument("spec",type=Path)
    p.add_argument("--plan-only",action="store_true")
    args=p.parse_args()
    spec=json.loads(args.spec.read_text())
    result=plan(spec) if args.plan_only else run_job(spec)
    print(json.dumps(result,indent=2))
    return 0 if args.plan_only or result["status"]=="accepted" else 1

if __name__=="__main__":
    raise SystemExit(main())
