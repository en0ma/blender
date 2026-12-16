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

## Production orchestration and MCP (Phase 6, initial subset)

From the repository root, with Blender on PATH:

```sh
python -m production.cli examples/annular.json --plan-only
python -m production.cli examples/annular.json
python -m venv .venv
.venv/bin/python -m pip install -r requirements-mcp.txt
.venv/bin/python -m production.mcp_server
```

The local stdio MCP server exposes five tools: list_skills, plan_production, execute_production, inspect_job, view_preview. Example client config (replace paths):

```json
{"mcpServers":{"blender-production":{"command":"/absolute/path/blender/.venv/bin/python","args":["-m","production.mcp_server"],"cwd":"/absolute/path/blender","env":{"BLENDER_EXECUTABLE":"/absolute/path/to/blender"}}}}
```

If your client does not support cwd, set PYTHONPATH to the absolute repository root instead. Configure BLENDER_WORKSPACE to override the local artifacts/jobs location. Allow up to 360 seconds for synchronous tool calls. No cloud credentials needed. Jobs use unique directories, bounded inputs, a 300-second process timeout, quality reports, preview images, SHA-256 artifact hashes and explicit acceptance. A narrow camera repair is allowed once. The real stdio client regression executes a Blender job and reads its preview. The initial catalog supports annular parts and organic sculptures, with optional basic turntable keyframes. The planner is deterministic; an external AI client must interpret prompts, select recipes and judge previews. No autonomous LLM loop, arbitrary Python MCP tool, semantic vision model, remote service or general animation recipe is exposed yet. This is not an OS sandbox.

## Complex production benchmark (Phase 7, industrial robot)

```sh
python -m production.cli examples/robot.json
```

The industrial_robot recipe builds a stylized multi-part articulated robot with procedural housings, rigid bone attachments, metal and enamel materials, an editable 61-frame animation, and a tool center validation marker. The job checks per-component topology, material assignment, endpoint accuracy, marker alignment, bone length and contact drift. It writes three motion frames in addition to requested inspection views. CI exercises this recipe through a real MCP client, including preview retrieval. See skills/industrial-robot.md. It is not a general six-axis industrial manipulator, collision simulation or measured artistic-quality benchmark.

## Automotive concept (Phase 8)

```sh
python -m production.cli examples/car.json
```

The concept_car recipe creates a continuous subdivided coupe body, four editable Boolean wheel arches, a separate tinted canopy, four detailed wheel assemblies, layered trim and lighting details. It validates evaluated per-part solids, body volume removed by the cuts, axle dimensions, wheel-center height, 61-frame travel and rolling consistency. CI requests the recipe through MCP and retrieves a preview. The editable scene and six PNG previews are produced for the example. See skills/automotive.md for workflow and limits. This is a stylized concept, not a photorealistic or engineering-certified car.

## General-purpose trusted Blender Studio

The fixed recipe catalog is retained for regression testing. The new separate local stdio server gives a trusted agent arbitrary native bpy execution, versioned .blend snapshots, scene inspection, Blender RNA discovery, actual image previews, and rollback. It does not require selecting a recipe.

Run from the repository root with the MCP virtual environment installed:

```sh
BLENDER_TRUSTED_CODE=1 .venv/bin/python -m studio.mcp_server
```

MCP client configuration (replace paths):

```json
{"mcpServers":{"blender-studio":{"command":"/absolute/path/blender/.venv/bin/python","args":["-m","studio.mcp_server"],"cwd":"/absolute/path/blender","env":{"BLENDER_TRUSTED_CODE":"1","BLENDER_EXECUTABLE":"/absolute/path/to/blender"}}}}
```

Tools: create_scene, scene_history, execute_bpy, inspect_scene, discover_api, render_scene, view_render, checkout_revision. Use current revision as an optimistic concurrency precondition. A successful edit writes a new .blend snapshot; failed edits leave the head unchanged under normal trusted operation. Checkout retains later revisions. Read/render operations run against a snapshot and do not commit changes. Attempts retain input, logs and result. A crashed host can leave a .lock directory; remove it only after confirming no active operation.

The worker runs arbitrary trusted Python with the local user's privileges. It is explicitly disabled unless BLENDER_TRUSTED_CODE=1. It is not an OS sandbox or safe remote execution service. Use only with trusted agents and an isolated disposable machine if reviewing unknown code. External resources must be packed or managed explicitly; snapshots version the .blend, not arbitrary external files. Each call starts a fresh Blender process, not persistent Python variables or GUI context. See skills/agent-production.md for the creative review loop. The new CI regression creates a model outside the recipe catalog, renders it, revises and animates it, tests failed execution and stale writes, and rolls back through real MCP.

## Autonomous multimodal agent (experimental)

The agent accepts an open-ended brief and optional PNG/JPEG references. A planner generates original incremental bpy scripts or requests native API discovery. A separate critic call receives actual multi-angle images and scene evidence, scores a fixed rubric, and proposes location-specific corrections. The bounded loop retains all attempts, rejects regressions according to provisional review scores, and restores the best reviewed revision. Motion mode samples start/middle/end poses; it is not video-based temporal analysis.

**Safety:** model-generated Python is arbitrary code, not sandboxed. Run only on a disposable isolated worker with no sensitive files, minimal privileges and restricted network access for Blender. The host model transport needs network access; ideally separate it from the worker. Both explicit opt-ins are required. Do not use a privileged workstation or untrusted reference files. References and renders are sent to the configured model provider.

```sh
export BLENDER_TRUSTED_CODE=1
export BLENDER_AGENT_ALLOW_GENERATED_CODE=1
export BLENDER_AGENT_API_KEY=... # set securely, never commit
python -m agent.cli "An elegant sculptural desk lamp, brushed brass and opal glass" --model YOUR_VISION_MODEL --reference reference.png --max-actions 8
```

Set BLENDER_AGENT_ENDPOINT to a compatible multimodal chat-completions URL if not using the default OpenAI endpoint. Choose models that support images and JSON-object output; --critic-model selects a separate reviewer. The CLI writes an agent-report.json with scores, evidence, decisions, failed attempts and selected .blend path. A candidate_for_human_review result is not a production-quality certification; budget_exhausted retains the best available reviewed revision. The normal CI uses scripted providers and real Blender, not a paid model. No live model quality evaluation has been performed by this implementation.

## Controlled live model evaluation

See [evaluation/README.md](evaluation/README.md) for the visual baseline audit and evaluation protocol. The separate manual [Live multimodal evaluation workflow](.github/workflows/live-agent.yml) requires a repository API secret and a compatible model ID. It runs generated bpy code inside a restricted network-disabled Docker worker, with only the active attempt writable and the revision directory mounted read-only. No paid model calls are triggered on push. The initial isolation regression tests Blender rendering, no external network, read-only revisions and missing credentials inside the worker. This is defense in depth, not a hardened multi-tenant sandbox.

The baseline CI images were visually inspected and are not considered professional quality. A live model run and independent artistic evaluation are still required.

## Blender-only craftsmanship test 01

A deliberately simple [ceramic bowl study](benchmarks/craftsmanship/README.md), authored directly in bpy without external models, generators or paid services. CI renders beauty, interior and underside views and a short lift/tilt/return video. Inspect actual images and video rather than treating a passing report as artistic approval.
