"""Persistent single-agent character workflow with explicit human handoffs.

A production orchestration guard, not a security sandbox or an art judge.
Use only trusted isolated workers. Each candidate refers to one scene revision.
"""
from pathlib import Path
import hashlib
import json
from studio import sessions

STAGES=(
    ("blockout","Primary forms and design","Reference brief, scale, silhouette and proportion; complete rough costume silhouette. Neutral front/side/back/three-quarter views."),
    ("sculpt","High-resolution design sculpt","Resolve anatomy, face, hands and clothing volumes. Sculpt secondary forms, review close-ups. No final rig or action."),
    ("costume","Complete character geometry","Construct garments, hair, footwear, backpack and functional accessories. Inspect fit, thickness, seams, layered surfaces and intersections."),
    ("retopology","Production topology and UVs","Preserve high-poly source, create deformation-friendly target topology, check wireframe, UV islands, distortion and texel density; match silhouette."),
    ("surfacing","Bake, texture, groom and shade","Bake required detail to target, author materials and hair. Review surface properties, lighting-neutral full-body views and close-ups."),
    ("character_approval","Finished static character","Review complete dressed character, turntable or multiple views, topology, UV and texture evidence. Fix defects before rigging. Do not substitute a glamour shot."),
    ("rigging","Rig and deformation","Skeleton, controls, skin weights, corrective shapes and representative pose tests. No final performance animation."),
    ("animation","Performance and physical motion","Animate approved rig; use appropriate motion references or licensed capture. Check contacts, timing, balance, deformation, secondary motion and full playback."),
    ("scene","Scene and final media","Build environment, camera and shot lighting; check continuity, composition, simulation and full final render. Preserve editable asset and actions."),
)

def stage_spec(index):
    name,title,criteria=STAGES[index]
    return {"id":name,"title":title,"criteria":criteria,
            "allow_rig":index>=6,"allow_animation":index>=7}

def stage_flags(stage,inventory):
    names=[s[0] for s in STAGES]
    if stage not in names: raise ValueError("Unknown stage")
    index=names.index(stage)
    flags=[]
    if inventory.get("truncated"): flags.append("inventory_truncated")
    objects=inventory.get("objects",[])
    if not any(o["type"]=="MESH" for o in objects): flags.append("no_mesh")
    if index<6 and any(o["type"]=="ARMATURE" or any(m["type"]=="ARMATURE" for m in o.get("modifiers",[])) for o in objects):
        flags.append("rig_before_character_approval")
    if index<7 and (inventory.get("action_count",0) or inventory.get("animation_datablocks",0)
                    or any(o.get("animated") for o in objects)):
        flags.append("animation_before_rig_approval")
    if 3<=index<=5 and not inventory.get("uv_mesh_count",0): flags.append("missing_uv_mesh")
    if index>=6 and not any(o["type"]=="ARMATURE" for o in objects): flags.append("missing_armature")
    return flags

def digest(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""): h.update(chunk)
    return h.hexdigest()

def directory(sid):
    return sessions.folder(sid)/"character-pipeline"

def status(sid):
    sessions.enabled()
    return sessions.read_json(directory(sid)/"state.json")

def start(brief,references=()):
    if not isinstance(brief,str) or not brief.strip(): raise ValueError("Provide design brief")
    if len(references)<1 or len(references)>6: raise ValueError("Supply 1–6 licensed or user-provided reference images")
    refs=[]
    for p in references:
        p=Path(p).resolve()
        if not p.is_file(): raise ValueError("Reference unavailable")
        refs.append({"path":str(p),"sha256":digest(p)})
    sid=sessions.create_session()["session_id"]
    p=directory(sid);p.mkdir()
    s={"session_id":sid,"brief":brief,"references":refs,"stage_index":0,
       "approved":[],"pending":None,"attempts":[],"last_approved_revision":0}
    sessions.write_json(p/"state.json",s)
    return s

def submit(sid,planner,critic,*,max_actions=8,resolution=640):
    from agent.loop import run
    p=directory(sid)
    with sessions.locked(p):
        s=status(sid)
        index=s["stage_index"]
        if index==len(STAGES): raise ValueError("Pipeline complete")
        if s["pending"] is not None: raise ValueError("Approve or reject the current candidate before another attempt")
        refs=[]
        for ref in s["references"]:
            if digest(ref["path"])!=ref["sha256"]: raise ValueError("Reference changed; start a new brief")
            refs.append(ref["path"])
        # Restart a stage from the approved upstream snapshot. All prior
        # candidate revisions and evidence remain available for inspection.
        head=sessions.state(sid)["head"]
        approved=s["last_approved_revision"]
        if head!=approved: sessions.checkout(sid,head,approved)
        spec=stage_spec(index)
        r=run(s["brief"]+"\nCurrent stage: "+spec["title"]+"\n"+spec["criteria"]+
              "\nPrevious review attempts: "+json.dumps(s["attempts"][-3:]),
              planner,critic,refs,session_id=sid,stage=spec,
              motion=spec["allow_animation"],max_actions=max_actions,resolution=resolution)
        s["attempts"].append({"stage":spec["id"],"status":r["status"],
                              "revision":r.get("best_revision"),"report":r["report_path"]})
        if r["status"]=="candidate_for_human_review":
            rev=r["best_revision"]
            s["pending"]={"stage":spec["id"],"revision":rev,
                "scene_sha256":digest(sessions.snapshot(sessions.folder(sid),rev)),
                "report":r["report_path"],"report_sha256":digest(r["report_path"])}
        sessions.write_json(p/"state.json",s)
        return s

def decide(sid,revision,*,approve,reviewer,notes):
    if type(approve) is not bool or not isinstance(reviewer,str) or not reviewer.strip() or not isinstance(notes,str) or not notes.strip():
        raise ValueError("Explicit human decision, reviewer and review notes required")
    p=directory(sid)
    with sessions.locked(p):
        s=status(sid);candidate=s["pending"]
        if not candidate or type(revision) is not int or candidate["revision"]!=revision:
            raise ValueError("No matching candidate")
        if sessions.state(sid)["head"]!=revision: raise ValueError("Candidate is not the current scene")
        if digest(sessions.snapshot(sessions.folder(sid),revision))!=candidate["scene_sha256"] or digest(candidate["report"])!=candidate["report_sha256"]:
            raise ValueError("Candidate evidence changed")
        entry={**candidate,"reviewer":reviewer,"notes":notes,"approved":approve}
        if approve:
            s["approved"].append(entry)
            s["last_approved_revision"]=revision
            s["stage_index"]+=1
        else:
            s["attempts"].append(entry)
            sessions.checkout(sid,revision,s["last_approved_revision"])
        s["pending"]=None
        sessions.write_json(p/"state.json",s)
        return s
