# Industrial robot production recipe

Build an editable mechanical assembly from continuous chamfered link shells, machined cylindrical hubs, annular bearings, a bolted base and a tool gripper. Assign rigid components to a connected two-bone armature and keep the static base separate. Use explicit reach targets and analytically solve joint rotations with a fixed elbow branch. Validate all visible components independently as solids, check material assignment, sample the entire trajectory, measure marker alignment and endpoint contact drift, and inspect several camera views.

Request the industrial_robot recipe through the same MCP tools as simpler assets. Set scale and accent intensity inside the documented ranges. The recipe includes a 61-frame articulated motion, not an animated gripper or turntable. Motion PNGs are accessible via view_preview with motion_001, motion_031 and motion_061.

Limitations: this is a stylized two-axis demonstrator, not a six-axis industrial robot, engineering simulation, collision-certified mechanism, or CAD-accurate asset. Overlaps at joints and fasteners are intentional; individual solid checks cannot detect inter-part collisions. Rendered frames require artistic review.
