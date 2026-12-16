# Blender-native motion capture

Motion capture is a source of human movement, not a substitute for animation skill. Preserve the source file and license/consent, identify movement, actor scale, capture rate, coordinate axes, rest pose and skeleton hierarchy. Keep authored and captured animation separate. Never label a synthetic fixture as mocap.

engine.skills.mocap provides a bounded BVH reader and explicit rest-aligned FK retargeter. It supports standard Y-up or Z-up source axes, root translation scale, ordered Euler channels, target rest-basis conversion, native quaternion actions, and explicit root-only planted-contact correction. Target bones retain their own lengths. Mapped hierarchy and anatomical rest directions must correspond; this is not automatic full-body retargeting, IK adaptation, or capture cleanup for arbitrary skeletons. Source frame spacing is retained, including fractional Blender frames. Source joint offsets are parsed but not used to infer scale or rest orientation. Root translation scale must be supplied. Nonroot translations are rejected.

Example in Blender Python with an already selected target rig and a compatible BVH:

```python
from engine.skills.mocap import read_bvh, retarget, contact_cleanup
clip = read_bvh("/path/to/licensed_capture.bvh")
rig = bpy.data.objects["Target"]
mapping = {"Hips":"root", "Upper":"thigh", "Lower":"shin", "Shoe":"foot"}
action = retarget(clip, rig, mapping, scale=.01, axis="Y_UP", fps=24)
# Optional: mark observed stance frames, not airborne or sliding intervals.
report = contact_cleanup(rig, "root", [{"bone":"foot","start":1,"end":3}])
```

For the runner, source mapping and rest alignment require separate work; the existing rig's root/pelvis and leg axes are not a drop-in match for an arbitrary humanoid capture. Preserve the original action before applying another. Root-only cleanup may shift the whole character, cannot enforce incompatible contacts, and may introduce transitions at window boundaries. Review residual, motion and full clip. Extend with foot IK and contact blending before production use. Review jump anticipation, gravity, landing, sliding friction and backpack overlap against observed motion. Do not pin a genuinely sliding foot.

CI creates a synthetic five-frame BVH with different target segment lengths, checks scale, joint flex, preserved lengths, explicit foot drift correction and malformed input rejection. This tests code, not real human motion. No licensed capture clip has been selected or imported yet.

A separate real-capture experiment now uses anatomical segment directions from CMU 127_21 to adapt to the runner's different hierarchy. See evaluation/capture-cmu12721.md for provenance and limitations. It is a jump/stop/run clip, not a slide.
