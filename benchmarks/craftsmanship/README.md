# Craftsmanship test 01: everyday ceramic bowl

The brief is deliberately simple. Make a realistic 16 cm cereal bowl from scratch using Blender's own modeling and animation tools. It should be a single connected hollow ceramic piece, with a convincing rounded lip, continuous smooth wall, a raised foot ring, satin celadon glaze and an unglazed foot. Use believable studio lighting and show the interior and underside. Animate a short lift, tilt and return to the table with a continuous motion and no floor penetration.

The script is authored directly in bpy, using an intentional cross-section, smooth cubic profile transitions, radial topology, UVs and native Blender material and animation features. No external models, textures, paid APIs, image generators or procedural asset catalog are used. This is a model-building demonstration by the coding assistant, not an autonomous agent evaluation.

Run:
```sh
python tools/run_blender.py --script benchmarks/craftsmanship/bowl.py --output artifacts/craftsmanship/bowl --timeout 900
```

CI uploads beauty.png, interior.png, underside.png, bowl.blend, numbered animation frames, animation.mp4 and the technical report. A human should judge the three stills and video for form, shading, material realism, contact and movement. The report checks size, closed topology, actual cavity, wall thickness and sampled floor clearance; it cannot establish artistic quality.
