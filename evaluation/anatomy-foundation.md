# Anatomical character foundation

The runner V1–V3 is retained as a regression asset; it is not the new artistic foundation. Create an original adult athletic masculine body in A-pose, approximately 1.82m design height, with no external meshes, textures or scan data. Neutral clay, opaque fitted study shorts; no explicit reproductive anatomical details.

Construct continuous forms through deliberately authored anatomical profiles (pelvis, ribcage, shoulder girdle, neck, cranium, jaw, arm, forearm, thigh, calf, foot and individual digits), local sculpted relief informed by muscle volumes and facial planes, native voxel fusion and modest surface polish. Eyes are separate orbital study objects. This is a first analytic sculpt, not a scan, and not a qualified anatomical assessment.

Evidence: editable Blender scene, full-length orthographic front/back/side, three-quarter, head, torso and hand closeups. Technical checks: connected solid body, human scale, garment geometry and rendered image existence. The sculpt mesh is intentionally dense and unrigged; no claim of game-ready topology or UVs. Assess proportion, silhouette, transitions, facial structure, hands and garment intersections before approving clothing or rigging. Compare against anatomy references and revise the same sculpt based on visible problems. Do not claim professional quality from this test alone.

The previous capture correction has its own separate workflow and remains available for future animation work.

## First build diagnosis
Run 49871937639 failed human_scale on both versions before rendering. Blender 4.5 reported one connected manifold surface (441140 vertices, 441146 faces), height 1.860163m, lowest point -0.040138m, A-pose span 1.153685m. The cross-section generator used tangent-oriented frames even for horizontal anatomical measurements; large foot center shifts tipped the planes and extended the sole downward. The correction uses fixed horizontal frames for zsections (including torso, head, leg, foot and shorts) and tangent frames only for oblique limbs/digits. The new gate checks 1.79–1.84m height and a plausible sole elevation, and the floor remains fixed at the intended sole level. Nonfatal quality checks now preserve renders and scene evidence before the final gate fails CI. The revised build still requires review; no visual approval claimed.
