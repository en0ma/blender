# Visual review and bounded repair

1. Select the actual subject meshes, excluding ground planes, cutters and other unrelated geometry.
2. Use evaluated world bounds to frame the front, back, side and three-quarter inspection cameras. Render transparent RGBA images for silhouettes.
3. Record dimensions, coverage, margins, alpha bounding box and luminance. Reject missing or clipped subjects. Compare silhouettes with a reference only when camera projection, orientation, resolution and mask conventions match.
4. If framing fails, recompute the orthographic camera fit once and render again. Preserve the failed and corrected evidence. Do not change subject geometry merely to improve a camera score.
5. Inspect beauty renders under representative lighting separately. Send aligned reference images, inspection views and metrics to a human or future multimodal critic. Treat subjective findings as hypotheses and validate targeted edits.

The current engine has no semantic vision model, material realism scoring, occlusion reasoning or general aesthetic evaluator. Silhouette IoU does not measure interior details, and a good score cannot guarantee fidelity. Transparent-film alpha is not an object-ID mask when other visible geometry is present.
