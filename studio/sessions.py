"""Host-side scene revision management. Trusted code is NOT sandboxed."""
import json
import os
from pathlib import Path
import re
import subprocess
import uuid
from contextlib import contextmanager

ROOT=Path(__file__).resolve().parents[1]

def enabled():
    if os.environ.get("BLENDER_TRUSTED_CODE")!="1":
        raise PermissionError("Set BLENDER_TRUSTED_CODE=1 only for a trusted local agent")

def workspace():
    return Path(os.environ.get("BLENDER_STUDIO_WORKSPACE",str(ROOT/"artifacts"/"studio"))).resolve()

def folder(session_id):
    if not isinstance(session_id,str) or not re.fullmatch("[0-9a-f]{32}",session_id):
        raise ValueError("Invalid session ID")
    root=workspace()
    p=(root/session_id).resolve()
    if p.parent!=root or not p.is_dir():
        raise ValueError("Unknown session")
    return p

def read_json(p):
    return json.loads(p.read_text(encoding="utf-8"))

def write_json(p,value):
    tmp=p.with_name(p.name+"."+uuid.uuid4().hex+".tmp")
    tmp.write_text(json.dumps(value,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    os.replace(tmp,p)

@contextmanager
def locked(p):
    # Cross-process fail-fast lock; a crashed host may require manual cleanup.
    lock=p/".lock"
    try:
        lock.mkdir()
    except FileExistsError:
        raise RuntimeError("Session is busy; retry after the active operation")
    try:
        yield
    finally:
        lock.rmdir()

def state(session_id):
    enabled()
    return read_json(folder(session_id)/"state.json")

def snapshot(p,rev):
    if type(rev) is not int or rev<0:
        raise ValueError("Invalid revision")
    f=p/"revisions"/f"{rev:06d}.blend"
    if not f.is_file():
        raise ValueError("Unknown revision")
    return f

def run(p,action,revision=None,**args):
    attempt=p/"attempts"/uuid.uuid4().hex
    attempt.mkdir(parents=True)
    request={"action":action,**args}
    if revision is not None:
        request["input"]=str(snapshot(p,revision))
    write_json(attempt/"request.json",request)
    # Do not deliberately forward API credentials to Blender. This is not a
    # security boundary: trusted code can still read the user's disk/network.
    allow={"PATH","HOME","USER","LOGNAME","TMPDIR","TEMP","TMP","SYSTEMROOT","WINDIR",
           "USERPROFILE","APPDATA","LOCALAPPDATA","LANG","LC_ALL","LD_LIBRARY_PATH",
           "XDG_RUNTIME_DIR","CUDA_VISIBLE_DEVICES","HIP_VISIBLE_DEVICES"}
    env={k:v for k,v in os.environ.items() if k.upper() in allow}
    env["BLENDER_STUDIO_ATTEMPT"]=str(attempt)
    command=[os.environ.get("BLENDER_EXECUTABLE","blender"),"--background",
             "--factory-startup","--disable-autoexec","--python-exit-code","1",
             "--python",str(ROOT/"studio"/"worker.py")]
    code=None
    error=None
    with (attempt/"blender.log").open("w",encoding="utf-8") as log:
        try:
            code=subprocess.run(command,env=env,cwd=attempt,stdout=log,
                                stderr=subprocess.STDOUT,timeout=300).returncode
        except (OSError,subprocess.TimeoutExpired) as exc:
            error=str(exc)
    report={}
    try:
        report=read_json(attempt/"result.json")
    except (OSError,ValueError):
        error=error or "Missing or invalid worker report"
    ok=code==0 and report.get("ok") is True
    result={"ok":ok,"attempt_id":attempt.name,"revision":revision,
            "report":report,"error":None if ok else error or report.get("error") or "Blender failed",
            "log_tail":(attempt/"blender.log").read_text(errors="replace")[-6000:]}
    write_json(attempt/"manifest.json",result)
    return attempt,result

def create_session():
    enabled()
    sid=uuid.uuid4().hex
    p=workspace()/sid
    (p/"revisions").mkdir(parents=True)
    attempt,result=run(p,"create")
    if not result["ok"] or not (attempt/"candidate.blend").is_file():
        raise RuntimeError(str(result))
    os.replace(attempt/"candidate.blend",p/"revisions"/"000000.blend")
    s={"session_id":sid,"head":0,"next_revision":1,
       "history":[{"revision":0,"parent":None,"message":"Empty scene","attempt_id":attempt.name}]}
    write_json(p/"state.json",s)
    return s

def execute(session_id,expected_revision,code,message="Agent edit"):
    enabled()
    if not isinstance(code,str) or not code.strip() or len(code)>200000:
        raise ValueError("Code must be 1–200000 characters")
    if not isinstance(message,str) or len(message)>500:
        raise ValueError("Invalid revision message")
    p=folder(session_id)
    with locked(p):
        s=read_json(p/"state.json")
        if type(expected_revision) is not int or expected_revision!=s["head"]:
            raise ValueError("Stale revision; inspect current session head")
        attempt,result=run(p,"execute",s["head"],code=code)
        if result["ok"] and (attempt/"candidate.blend").is_file():
            rev=s["next_revision"]
            os.replace(attempt/"candidate.blend",p/"revisions"/f"{rev:06d}.blend")
            s["history"].append({"revision":rev,"parent":s["head"],"message":message,
                                 "attempt_id":attempt.name})
            s.update(head=rev,next_revision=rev+1)
            write_json(p/"state.json",s)
            result["revision"]=rev
        else:
            result["ok"]=False
            result["error"]=result["error"] or "No candidate scene saved"
        result["head"]=s["head"]
        write_json(attempt/"manifest.json",result)
        return result

def checkout(session_id,expected_revision,revision):
    enabled()
    p=folder(session_id)
    with locked(p):
        s=read_json(p/"state.json")
        if type(expected_revision) is not int or expected_revision!=s["head"]:
            raise ValueError("Stale revision")
        if revision not in [r["revision"] for r in s["history"]] or type(revision) is not int:
            raise ValueError("Unknown revision")
        snapshot(p,revision)
        s["head"]=revision
        write_json(p/"state.json",s)
        return s

def query(session_id,revision,action,**args):
    enabled()
    p=folder(session_id)
    if action not in ("inspect","api","render"):
        raise ValueError("Unknown query")
    if revision not in [r["revision"] for r in state(session_id)["history"]]:
        raise ValueError("Unknown revision")
    _,result=run(p,action,revision,**args)
    return result

def preview(session_id,attempt_id):
    enabled()
    if not isinstance(attempt_id,str) or not re.fullmatch("[0-9a-f]{32}",attempt_id):
        raise ValueError("Invalid attempt ID")
    base=folder(session_id)/"attempts"/attempt_id
    p=(base/"preview.png").resolve()
    if p.parent!=base.resolve() or not p.is_file():
        raise ValueError("Preview unavailable")
    if not read_json(base/"manifest.json")["ok"]:
        raise ValueError("Render failed")
    return p
