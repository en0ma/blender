# Runner refinement 02

Retains runner.py as the baseline. runner_refined.py adds anatomically informed calf/shoulder shapes, controlled garment folds, four keyframed joint-compression shape keys, separate glove digits, seam/pocket details, rougher fabric with sheen, restrained colors, and closer portraits. A seventeenth bone drives a bounded damped backpack pitch, with blended shoulder strap weights.

Motion uses a 9.81 m/s² parabolic **hip proxy** over the airborne interval, a lower slide with a more extended leading leg, and constant-deceleration forward travel during the main slide. Native keyframes and analytic leg IK remain editable. The animation is authored, not captured. No actual mocap recording is included, no full dynamics or cloth simulation, and hip motion is not full-body COM validation. Separate fingers are rigidly attached, not individually articulated. No complete collision, deformation, friction-force or game-engine validation.

New regression checks: posed hip acceleration, slide deceleration, leading knee angle, activated corrective shapes, bounded pack pitch, normalized weights, evaluated ground clearance and full 73-frame output at 24 fps. Render evidence is stored separately from the original benchmark. Compare the actual stills and full motion against the baseline (CI #14), and do not claim improved artistic quality before visual review.
