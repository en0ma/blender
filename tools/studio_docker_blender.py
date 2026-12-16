#!/usr/bin/env python3
"""Run only the Studio worker in a restricted Docker container.

The host agent calls this as BLENDER_EXECUTABLE. No host HOME, Docker socket,
repository, credentials, or network are mounted. Only the current attempt is
writable; prior scene snapshots are read-only. This is defense in depth,
not a guarantee against malicious native code or container escapes.
"""
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
EXPECTED=["--background","--factory-startup","--disable-autoexec",
          "--python-exit-code","1","--python",str(ROOT/"studio"/"worker.py")]

def main():
    if sys.argv[1:]!=EXPECTED:
        raise SystemExit("This launcher accepts only the Studio worker invocation")
    attempt=Path(os.environ["BLENDER_STUDIO_ATTEMPT"]).resolve(strict=True)
    session=attempt.parent.parent
    revisions=(session/"revisions").resolve(strict=True)
    if (attempt.parent.name!="attempts" or not re.fullmatch("[0-9a-f]{32}",attempt.name)
        or not re.fullmatch("[0-9a-f]{32}",session.name) or revisions.parent!=session):
        raise SystemExit("Invalid Studio attempt layout")
    if any("," in str(p) for p in (attempt,revisions)):
        raise SystemExit("Unsupported mount path")
    name="blender-studio-"+attempt.name
    cmd=["docker","run","--rm","--name",name,"--network","none","--read-only",
         "--cap-drop","ALL","--security-opt","no-new-privileges",
         "--pids-limit","256","--memory","5g","--memory-swap","5g","--cpus","2",
         "--user",f"{os.getuid()}:{os.getgid()}",
         "--tmpfs","/tmp:rw,nosuid,nodev,size=1g","--shm-size","256m",
         "--env","HOME=/tmp","--env","XDG_CACHE_HOME=/tmp",
         "--env","BLENDER_STUDIO_ATTEMPT="+str(attempt),
         "--mount",f"type=bind,src={attempt},dst={attempt}",
         "--mount",f"type=bind,src={revisions},dst={revisions},readonly",
         "--workdir",str(attempt),"blender-studio-worker:4.5.0",
         *EXPECTED[:-1],"/opt/studio/studio/worker.py"]
    try:
        return subprocess.run(cmd,timeout=270).returncode
    except subprocess.TimeoutExpired:
        return 124
    finally:
        subprocess.run(["docker","rm","-f",name],stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL,timeout=15,check=False)

if __name__=="__main__":
    raise SystemExit(main())
