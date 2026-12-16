# Craftsmanship test 02 — stylized adventure runner

Build an original stylized game-character concept with an orange jacket, navy trousers, ivory helmet/visor, trail shoes, gloves and a teal backpack. The backpack and straps follow the body. The character anticipates, jumps forward, lands, slides, then stands up. Use editable Blender geometry, native bones, skin weights and authored poses; no external models or animation files.

The character is deliberately stylized, not a photoreal human. This is a direct bpy modeling demonstration, not proof of autonomous AI proficiency. A native armature drives continuous sleeves and trousers with smooth joint weights; jacket, helmet, backpack and shoes have rigid bone attachments. The 73-frame animation is kinematically authored using explicit contact targets and leg IK, not physics simulation. CI checks component solids, normalized weights, ankle tracking, sampled ground clearance, and frame output. Review actual renders for silhouette, deformation, contact, timing, backpack attachment and visible intersections. Not a game-engine-ready certification; optimized topology, retopology, UV texture sets, engine export and full collision testing are outside this first study.

Run locally:
```sh
python tools/run_blender.py --script benchmarks/craftsmanship/runner.py --output artifacts/craftsmanship/runner --timeout 1200
```
