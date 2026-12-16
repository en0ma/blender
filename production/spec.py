"""Strict and bounded job specifications shared by host and Blender."""
import math

CATALOG={
    "annular_part":{"description":"Parametric machined annular part",
                    "parameters":{"radius":[.2,3.0,1.0],"height":[.1,3.0,.5],
                                  "bore_ratio":[.15,.8,.45]}},
    "concept_car":{"description":"Stylized continuous-surface coupe with wheel arches and rolling motion",
                   "parameters":{"scale":[.75,1.25,1.0],"paint_red":[.02,.9,.12],
                                 "paint_green":[.02,.9,.32],"paint_blue":[.02,.9,.75]}},
    "industrial_robot":{"description":"Animated industrial-style two-axis robot with rigid armature attachments",
                        "parameters":{"scale":[.7,1.4,1.0],"accent":[.15,1.,.8]}},
    "organic_sculpture":{"description":"Subdivided asymmetric glazed sculpture",
                    "parameters":{"radius":[.2,1.5,.7],"height":[.5,4.,2.4],
                                  "twist":[-2.,2.,1.2],"lobes":[0,8,5]}}
}

def normalize(spec):
    if not isinstance(spec,dict) or set(spec)-{"skill","parameters","views","resolution","turntable"}:
        raise ValueError("Invalid job fields")
    skill=spec.get("skill")
    if not isinstance(skill,str) or skill not in CATALOG:
        raise ValueError("Unknown skill")
    raw=spec.get("parameters",{})
    bounds=CATALOG[skill]["parameters"]
    if not isinstance(raw,dict) or set(raw)-set(bounds):
        raise ValueError("Unknown skill parameter")
    params={}
    for k,(lo,hi,default) in bounds.items():
        v=raw.get(k,default)
        if type(v) not in (int,float) or not math.isfinite(v) or not lo<=v<=hi:
            raise ValueError("Invalid parameter: "+k)
        if k=="lobes" and type(v) is not int:
            raise ValueError("lobes must be integer")
        params[k]=v
    views=spec.get("views",["front","right","three_quarter"])
    if (not isinstance(views,list) or not 1<=len(views)<=4
            or any(not isinstance(v,str) or v not in ("front","right","back","three_quarter") for v in views)
            or len(set(views))!=len(views)):
        raise ValueError("Invalid views")
    res=spec.get("resolution",320)
    if type(res) is not int or not 128<=res<=768:
        raise ValueError("resolution must be integer in [128,768]")
    turntable=spec.get("turntable",False)
    if type(turntable) is not bool:
        raise ValueError("turntable must be boolean")
    if skill in ("industrial_robot","concept_car") and turntable:
        raise ValueError("This recipe uses its own motion instead of turntable")
    return dict(skill=skill,parameters=params,views=views,resolution=res,turntable=turntable)

def plan(spec):
    s=normalize(spec)
    return {"spec":s,"steps":["construct:"+s["skill"],"validate_geometry","assign_material",
                "validate_material"]+(["animate_articulated_robot","validate_motion","render_motion_frames"] if s["skill"]=="industrial_robot" else (["animate_vehicle_roll","validate_motion","render_motion_frames"] if s["skill"]=="concept_car" else (["animate_turntable"] if s["turntable"] else [])))+
                ["render_and_validate:"+v for v in s["views"]]+["save_editable_scene","write_report"]}
