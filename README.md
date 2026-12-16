# Blender Production Engine

A code-first foundation for an AI-driven 3D production pipeline using real headless Blender. This first milestone is a deterministic execution and technical-quality harness, not a trained model or a complete autonomous artist.

## Run locally

Install Blender 4.5 LTS (or 4.2 LTS) and Python 3.10+. From the repository root:

```sh
python tools/run_blender.py --blender blender --script benchmarks/production.py --output artifacts
```

The runner launches a fresh Blender process with factory settings, disables automatic script loading, propagates Python failures, imposes a timeout and captures the log. Only execute trusted scripts: arbitrary bpy/Python is not a sandbox.

## Tests and evidence

GitHub Actions runs the benchmark in Blender 4.2 and 4.5 on Linux, CPU only. Each run uploads a log, JSON quality report, editable .blend file and three PNG frames. Checks cover manifold gear geometry, dimensional accuracy, shader nodes, Geometry Nodes evaluation, armature deformation, mechanical keyframes and actual Cycles rendering. The report measures technical correctness, not artistic quality.

## Next milestones

- Scene inspection API and controlled MCP adapter over the runner.
- Reusable modeling, UV, material, rigging and animation skills.
- Reference-driven multi-view critique and iterative repairs.
- More difficult benchmarks: human topology, cloth, contact motion, scene assembly and temporal consistency.
- Optional GPU workers and specialist geometry/motion models.

No AI keys or paid service credentials are required for the initial benchmark.

## Advanced geometry (Phase 2)

```sh
python tools/run_blender.py --script benchmarks/geometry.py --output artifacts/geometry
```

The reusable `engine.geometry` module provides closed annular surfaces of revolution, parallel-transport tube sweeps, and non-destructive exact Boolean cuts. `engine.inspection` measures evaluated world-space mesh topology, connected components, finite coordinates, winding consistency, surface area and volume. The benchmark checks analytical volumes, validates evaluated meshes, rejects open and disconnected negative controls, and saves two inspection renders and a .blend file.

Limitations: the lathe accepts simple positive-radius cross sections; sweep callers must avoid self-intersections and excessive curvature. The solid gate does not certify self-intersection freedom, artistic quality, animation quality or manufacturing tolerances. These are technical building blocks for later agent skills.

## Expert skills (Phase 3, initial subset)

```sh
python tools/run_blender.py --script benchmarks/skills.py --output artifacts/skills
```

The `engine.skills` package adds an editable organic loft with quad sidewalls, subdivision, packed UV side/cap islands, and a procedural ceramic PBR shader graph. `skills/organic-surface.md` documents the intended workflow and review gates for an agent or artist. The benchmark checks evaluated topology, UV bounds and degeneracy, connected shader paths, negative controls, editable file roundtrip, and three camera views. It does not prove UV overlap freedom, anatomy, general retopology or artistic quality. CI caches verified Blender release archives and retries HTTP failures.

## Visual inspection (Phase 4, deterministic foundation)

```sh
python tools/run_blender.py --script benchmarks/vision.py --output artifacts/vision
```

`engine.vision` fits orthographic cameras to evaluated world-space mesh bounds and measures actual transparent RGBA renders: foreground coverage, borders, alpha bounding boxes, luminance and silhouette intersection-over-union. The suite compares a rendered sphere to an analytical reference, introduces clipping, verifies camera repair, detects empty and near-black subjects, and renders four views of an organic sculpture in portrait and landscape formats. See `skills/visual-review.md` for the review procedure. This is deterministic visual QA, not a semantic AI critic or artistic-quality score.

## Articulated animation (Phase 5, initial subset)

```sh
python tools/run_blender.py --script benchmarks/animation.py --output artifacts/animation
```

`engine.skills.rigging` creates a two-link armature, solves planar analytical IK, supports a native Blender IK constraint, and builds a deformable sleeve with normalized vertex weights. `engine.motion` measures sampled speed, acceleration, endpoint contact drift and path length. The benchmark bakes 49 frames of root/FK motion, tests native IK, verifies skin endpoint tracking and subframe contact, rejects deliberate sliding and teleport defects, saves three renders and reloads the editable animation. See `skills/articulated-motion.md`. This is not yet a general character animator or full collision/contact solver.
