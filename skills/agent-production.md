# General-purpose agent production loop

Do not treat the recipe catalog as a capability ceiling. Trusted Studio permits original Python and native Blender features, including imports and reusable skills.

1. Establish a brief: intended asset, references, scale, use case, target style, animation requirements and delivery formats. Separate observed reference details from assumptions.
2. Plan silhouette, proportions, construction strategy, materials, rig and shot before adding detail. Use API discovery for uncertain Blender properties and operators.
3. Block out the major shapes in an editable scene. Render front, side, back and three-quarter views; compare actual images to references, not code or object counts.
4. Record specific visual defects and prioritize corrections. Each revision should address a concrete problem (e.g. shoulder width, surface continuity, foot contact), not just add primitives.
5. Refine geometry, materials, UVs and deformation. Inspect evaluated meshes and render representative frames. For motion, inspect multiple poses and timing, not just endpoints.
6. Retain revision history and failed attempts. Roll back if an edit reduces quality. Technical and artistic gates are separate.
7. Require a human or capable multimodal model to review actual renders and animation. Never claim production readiness from CI, silhouette coverage or manifold checks alone.

The studio can now be driven by the experimental agent/ loop using an external multimodal LLM. It does not currently include its own trained LLM, image-to-3D model, motion model, licensed asset library, or professional artistic evaluator. An external agent must supply reasoning. Arbitrary code is local trusted execution, not sandboxed; never run untrusted generated code on a privileged host.

Apply the standards in skills/artistic-realism.md. Prefer original Blender-native construction; distinguish authored motion, motion reference, and actual capture. Treat scientific plausibility and visual craftsmanship as explicit review criteria.

For character projects use the enforced stage controller and review criteria in skills/professional-character.md; do not use the unscoped generic loop as the production approval path.
