# Blender production agent instructions

Read skills/agent-production.md first. The structured recipe MCP is a limited regression and reusable skill interface, not the ceiling of Blender capability. For original assets, use the opt-in local trusted Studio MCP with scene revisions, native API discovery and original bpy code. Review actual images before declaring quality. Test positive and negative cases against real Blender. Retain failed attempts and do not commit generated artifacts or credentials.

Trusted Studio executes arbitrary Python with local user privileges. Never enable it for untrusted callers or expose it to a network. Use a disposable isolated worker with no secrets for untrusted code; the current process separation is not an OS sandbox.

Read skills/artistic-realism.md for every modeling/animation task. Prioritize art, anatomy/biology, physically motivated materials, motion mechanics, and observed or licensed capture references. Preserve baseline visual evidence. Never certify production quality from CI alone.

For a character deliverable use the staged professional workflow in skills/professional-character.md and agent.character_pipeline. Do not animate or dress final scenes before static character approval.
