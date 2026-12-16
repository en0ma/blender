"""Operator-driven character pipeline. A model cannot self-approve."""
import argparse
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from agent import character_pipeline as p
from agent.provider import ChatProvider

def main():
    parser=argparse.ArgumentParser()
    sub=parser.add_subparsers(dest="command",required=True)
    a=sub.add_parser("start");a.add_argument("--brief",required=True);a.add_argument("--reference",action="append",required=True)
    a=sub.add_parser("status");a.add_argument("session")
    a=sub.add_parser("run");a.add_argument("session");a.add_argument("--model",required=True);a.add_argument("--critic");a.add_argument("--actions",type=int,default=8)
    for command in ("approve","reject"):
        a=sub.add_parser(command);a.add_argument("session");a.add_argument("revision",type=int);a.add_argument("--reviewer",required=True);a.add_argument("--notes",required=True)
    args=parser.parse_args()
    if args.command=="start": result=p.start(args.brief,args.reference)
    elif args.command=="status": result=p.status(args.session)
    elif args.command=="run": result=p.submit(args.session,ChatProvider(args.model),ChatProvider(args.critic or args.model),max_actions=args.actions)
    else: result=p.decide(args.session,args.revision,approve=args.command=="approve",reviewer=args.reviewer,notes=args.notes)
    print(json.dumps(result,indent=2))
if __name__=="__main__": main()
