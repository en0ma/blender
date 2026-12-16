# Organic surface skill

Use for sculptures, housings, and smooth forms with ordered elliptical cross sections. Do not use as a universal human/creature anatomy or retopology solver.

1. Establish the silhouette from front and side references. Sample sections at shape transitions; keep z increasing and radii positive.
2. Use `engine.skills.surfaces.organic_loft` to create an editable quad-sided cage with bounded subdivision. Keep support rings near the ends if needed.
3. Inspect the evaluated mesh with `engine.inspection.inspect_mesh`; require `solid_pass`. Check the base UV layout with `inspect_uv`.
4. Use `engine.skills.materials.ceramic` for glazed ceramic; adapt the graph to the intended physical material instead of applying it indiscriminately.
5. Render front, side and rear/three-quarter views. Compare silhouettes with references; inspect cap pinching and deformation before approving.
6. Change section parameters and rerun checks. Keep source parameters and the editable blend.

Technical gates do not certify reference likeness, UV overlap absence, self-intersection freedom, or artistic quality. Human or vision review remains required.
