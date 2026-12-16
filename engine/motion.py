"""Deterministic motion analysis with physical units and declared contact windows."""
import math
from mathutils import Vector


def motion_metrics(samples, fps, contact_windows=()):
    """Samples: ordered (frame, world-position) pairs on a regular frame grid.

    Contact windows are inclusive frame ranges with an expected stationary point.
    """
    if not math.isfinite(fps) or fps<=0 or len(samples)<3:
        raise ValueError("Need at least three regularly sampled poses and positive FPS")
    frames=[f for f,_ in samples]
    points=[Vector(p) for _,p in samples]
    if any(not math.isfinite(c) for p in points for c in p):
        raise ValueError("Nonfinite motion")
    step=frames[1]-frames[0]
    if step<=0 or any(b-a!=step for a,b in zip(frames,frames[1:])):
        raise ValueError("Frames must be regularly spaced")
    dt=step/fps
    velocities=[(b-a)/dt for a,b in zip(points,points[1:])]
    accelerations=[(b-a)/dt for a,b in zip(velocities,velocities[1:])]
    contacts=[]
    for start,end in contact_windows:
        window=[p for f,p in zip(frames,points) if start<=f<=end]
        if len(window)<2 or start not in frames or end not in frames:
            raise ValueError("Contact window must include two or more sampled poses and both endpoints")
        contacts.append({"start":start,"end":end,
                         "max_drift":max((p-window[0]).length for p in window),
                         "path_length":sum((b-a).length for a,b in zip(window,window[1:]))})
    return {"sample_count":len(points),"duration_seconds":(frames[-1]-frames[0])/fps,
            "max_speed":max(v.length for v in velocities),
            "max_acceleration":max(a.length for a in accelerations),
            "max_step":max((b-a).length for a,b in zip(points,points[1:])),
            "contacts":contacts}


def motion_gate(metrics, *, max_speed, max_acceleration, max_contact_drift):
    if min(max_speed,max_acceleration,max_contact_drift)<0:
        raise ValueError("Thresholds must be nonnegative")
    defects=[]
    if metrics["max_speed"]>max_speed: defects.append("excessive_speed")
    if metrics["max_acceleration"]>max_acceleration: defects.append("excessive_acceleration")
    if any(c["max_drift"]>max_contact_drift for c in metrics["contacts"]):
        defects.append("contact_sliding")
    return defects
