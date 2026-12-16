# Articulated motion skill

Start with an anatomically or mechanically meaningful skeleton and rest pose. The initial reusable implementation is restricted to planar two-link chains.

1. Define bone lengths, reachable target positions, root motion and explicit contact windows.
2. Use the analytical IK solver with a fixed bend branch, or a native IK constraint for interactive target control.
3. For deterministic baked motion, unwrap angles and keyframe FK poses at the intended sample rate. Preserve the editable rig.
4. Skin the model with normalized influences and inspect evaluated deformation. Verify endpoint alignment and fixed bone lengths.
5. Measure position error, speed, acceleration, contact drift and intermediate poses. Set thresholds appropriate to the object's scale and intended motion, rather than copying benchmark values.
6. Inspect motion from multiple viewpoints and adjust timing, posing and weighting. Technical checks do not establish natural character acting.

The current skill does not implement general 3D IK, pole controls, anatomically correct weight painting, joint-limit enforcement, retargeting, collision/ground penetration detection or full biped locomotion. The contact metric tracks a nominated endpoint, not the entire foot surface.
