# Professional character production (Blender only)

One general-purpose agent performs artist tasks in sequence, retaining native scene revisions. Do not substitute a media generator, downloaded base model, or primitive recipe for deliberate design. References may inform original work. The target is a complete editable asset, not merely an attractive image.

Sources reviewed:
- Blender Studio, Realistic Character Workflow, Design Sculpting: https://studio.blender.org/training/realistic-human-research/design-sculpting/
- Blender Studio, Modeling: https://studio.blender.org/tools/pipeline-overview/asset-creation/modeling
- Blender Studio, Rigging: https://studio.blender.org/tools/pipeline-overview/asset-creation/rigging
- Blender Studio, Generic Retopology: https://studio.blender.org/training/realistic-human-research/retopology/
- Magno Coutinho, AAA character workflow: https://80.lv/articles/learn-how-to-create-a-real-time-character-for-aaa-games-in-zbrush
- Adobe, baking concepts (implement via Blender bake, not Adobe software): https://experienceleague.adobe.com/en/docs/substance-3d/bakers/getting-started/what-is-baking

## Stage contract
Before blockout establish an approved brief/reference board: target medium, scale, anatomy, identity, silhouette, costume, materials, action requirements, budget and delivery. Record provenance and distinguish observed vs inferred details. Study multiple angles, not a single glamour image.

1. Blockout: primary forms and full costume silhouette. Use simple shapes freely at this stage; resolve proportion and visual hierarchy before detail.
2. Design sculpt: build primary, secondary, then tertiary forms. Face planes and anatomical landmarks, shoulders, hands, joints, hair mass, garment thickness and purposeful folds. Use native sculpting, edit meshes, subdivision, remeshing, curves and surface reprojection as appropriate. Do not confuse voxel count with quality.
3. Complete costume and equipment: pattern panels, seams, layered textiles, load paths, hardware, grooming, functional pockets, shoes and backpack. Inspect intersections and construction. Articulation requirements inform modeling before a rig exists.
4. Retopology and UV: preserve high-poly source. Make deliberate deformation loops and suitable vertex density; review wireframes, face/hand/joint loops, UV overlaps, stretch, seams and texel density. No universal polygon budget: choose per target.
5. Surfacing: use Blender Cycles bake, image textures, paint, procedural layers, material nodes, hair/curves. Inspect bake errors and color spaces. Physically motivated skin, dielectric fabric, metal, rubber, glass, wear and dirt; avoid plastic appearance. Pores and stitching follow correct scale.
6. Finished static asset review: complete clothed character with neutral material inspection, face/hands/equipment close-ups, multi-angle or turntable, wireframe and UV/bake evidence. Reject major visible defects. No animation or scene dressing to conceal poor modeling.
7. Rig/deformation: use native bones, constraints, controls, weighting, corrective shape keys, IK and pose tests; preserve high-poly and production meshes. This strict project gate postpones final rigging; real studios may do temporary rig tests earlier.
8. Motion: use observed movement or licensed mocap where useful. Inspect full clip, contacts, momentum, balance, timing, cloth and backpack response. Do not mislabel authored animation as capture.
9. Scene: environment, camera, lighting, staging, simulation and final media. Maintain editable native assets, action data and render settings.

Every stage is independently assessed. Use matched views and before/after comparisons. Require specific visible observations, location and remedy; judge the current stage only, not absence of future detail. A candidate must have no major defects and each relevant score at least the configured threshold. Scores are provisional; a human reviewer must inspect evidence before advancing. Final geometry approval is not a proof of production readiness. If a later edit breaks an earlier approval, return to the appropriate stage in a new review cycle; never conceal regression. Do not use lighting, materials, animation or scene as a substitute for modeling. Keep asset evidence and rejected revisions.

Use agent.character_pipeline for the enforced stage sequence. Legacy generic loop remains available for experiments, not the approved character-production path. Scope checks catch common premature rig/action use, not every possible bpy operation. Reviewer identity is an explicit operator assertion, not authentication. Neutral inspection cameras/lights are permitted at every stage. Current renders are limited; operators must separately inspect missing close-ups, wireframe, UV and full motion evidence before approving. No live model artistic capability is proven by scripted tests.
