"""Synchronous local job execution with unique directories and explicit acceptance."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import uuid
from production.spec import normalize

ROOT=Path(__file__).resolve().parents[1]

def workspace():
    return Path(os.environ.get("BLENDER_WORKSPACE",str(ROOT/"artifacts"/"jobs"))).resolve()

def job_path(job_id):
    if not isinstance(job_id,str) or not re.fullmatch("[0-9a-f]{32}",job_id):
        raise ValueError("Invalid job ID")
    base=workspace()
    p=(base/job_id).resolve()
    if p.parent!=base:
        raise ValueError("Invalid job directory")
    return p

def get_job(job_id):
    return json.loads((job_path(job_id)/"manifest.json").read_text())

def preview_path(job_id,view):
    if view not in ("front","right","back","three_quarter","motion_001","motion_031","motion_061"):
        raise ValueError("Unknown view")
    folder=job_path(job_id)
    path=(folder/(view+".png")).resolve()
    if path.parent!=folder or not path.is_file():
        raise ValueError("Preview unavailable")
    return path

def digest(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024*1024),b""):
            h.update(chunk)
    return h.hexdigest()

def run_job(spec):
    s=normalize(spec)
    jid=uuid.uuid4().hex
    folder=job_path(jid)
    folder.mkdir(parents=True,exist_ok=False)
    (folder/"spec.json").write_text(json.dumps(s,indent=2)+"\n")
    env=dict(os.environ,BLENDER_JOB_OUTPUT=str(folder),BLENDER_JOB_SPEC=str(folder/"spec.json"))
    command=[os.environ.get("BLENDER_EXECUTABLE","blender"),"--background","--factory-startup",
             "--disable-autoexec","--python-exit-code","1","--python",str(ROOT/"production"/"worker.py")]
    status="failed"
    code=None
    error=None
    with (folder/"blender.log").open("w",encoding="utf-8") as log:
        try:
            code=subprocess.run(command,env=env,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,
                                timeout=300).returncode
        except (OSError,subprocess.TimeoutExpired) as exc:
            error=str(exc)
    report={}
    try:
        report=json.loads((folder/"report.json").read_text())
    except (OSError,ValueError):
        error=error or "Missing or invalid quality report"
    required=["scene.blend","report.json"]+[v+".png" for v in s["views"]]
    checks=report.get("checks",{})
    expected={"geometry","material",*("view_"+v for v in s["views"])}
    if s["turntable"]: expected.add("turntable")
    if s["skill"] in ("industrial_robot","concept_car"):
        expected.update({"motion_view_1","motion_view_31","motion_view_61"})
        expected.update({"articulated_motion"} if s["skill"]=="industrial_robot" else {"vehicle_dimensions","vehicle_motion"})
        required.extend(["motion_001.png","motion_031.png","motion_061.png"])
    if (code==0 and report.get("passed") is True and expected<=set(checks)
            and all(c.get("passed") is True for c in checks.values())
            and all((folder/f).is_file() and (folder/f).stat().st_size>0 for f in required)):
        status="accepted"
    else:
        error=error or report.get("error") or "Job did not satisfy acceptance gates"
    artifacts={}
    for f in sorted(folder.iterdir()):
        if f.is_file() and not f.is_symlink():
            artifacts[f.name]={"bytes":f.stat().st_size,
                               "sha256":digest(f)}
    manifest={"job_id":jid,"status":status,"exit_code":code,"error":error,
              "directory":str(folder),"spec":s,"report":report,"artifacts":artifacts}
    (folder/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
    return manifest
