# Artistic and physical production standards

Blender is the primary creation tool. Do not require generative 3D services, external assets, or mocap where authored geometry/animation can meet the brief. Use captured movement as reference or source motion when available and licensed. Never label authored motion as captured.

For every asset:
- Study references and real structure. Define scale, silhouette, proportions, intended use, construction logic and materials before detail. Use anatomy (skeleton, joints, muscle volumes, deformation) for living subjects; use engineering and physical construction for objects.
- Choose Blender-native modeling, sculpting, curves, surfaces, topology, rigging, shading and simulation appropriate to the task. Build shapes deliberately, not a collection of loosely related primitives.
- Materials: use physically motivated dielectric vs metallic behavior, roughness, transmission, subsurface, microstructure and plausible wear. A shader approximates optical behavior, not chemical simulation. State assumptions.
- Motion: establish pose clarity, anticipation, force, balance, momentum, contacts, acceleration, friction, overlap, inertia and follow-through. Use the correct time/length units. Compare against observed real motion; use licensed mocap or recorded reference when suitable. If using mocap, inspect source skeleton, coordinate convention, scale, frame rate, bone correspondence and contacts; clean and retarget, then review the result. If no capture/reference is available, label motion as authored and do not claim empirical validation.
- Review actual renders under neutral and revealing lighting; review front/back/side and close-ups. Evaluate silhouettes, shading, material separation, anatomical credibility, garment behavior, intersections, pose timing and contact. Watch the complete clip; still frames cannot certify temporal quality.
- Keep a baseline and refine the same asset. Record visible defects, targeted edits and before/after evidence, including unfavorable comparisons. Technical gates are minimum requirements, not artistic acceptance.

Aesthetic and scientific evaluation are complementary: numerical checks cannot certify art, and a pleasing render cannot establish physical accuracy. Require human review for production approval.

For compatible BVH files, see skills/mocap-retargeting.md. Validate source provenance and rest alignment before applying motion; retain the authored action and review actual capture-derived movement separately.
