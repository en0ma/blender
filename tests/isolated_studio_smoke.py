"""Actual Blender execution in the restricted container; no model credentials."""
import os
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from studio import sessions

def main():
    os.environ["BLENDER_TRUSTED_CODE"]="1"
    s=sessions.create_session()
    sid=s["session_id"]
    result=sessions.execute(sid,0,"""
import os
import socket
from pathlib import Path
assert 'BLENDER_AGENT_API_KEY' not in os.environ
assert 'OPENAI_API_KEY' not in os.environ
assert not Path('/var/run/docker.sock').exists()
assert not Path('/opt/studio/.git').exists()
try:
    Path('/opt/studio/write-test').write_text('should fail')
except OSError:
    pass
else:
    raise AssertionError('Container filesystem writable')
try:
    socket.create_connection(('1.1.1.1',443),timeout=1)
except OSError:
    pass
else:
    raise AssertionError('External network reachable')
bpy.ops.mesh.primitive_uv_sphere_add(radius=1)
bpy.context.object.name='Isolated geometry'
bpy.context.scene.world=bpy.data.worlds.new('World')
bpy.context.scene.world.use_nodes=True
""","Isolation and bpy test")
    assert result["ok"],result
    r=sessions.query(sid,1,"render",direction=[3,-5,2],resolution=128,frame=1)
    assert r["ok"] and r["report"]["data"]["metrics"]["foreground_pixels"]>0,r
    assert sessions.preview(sid,r["attempt_id"]).is_file()
    bad=sessions.execute(sid,1,"""
from pathlib import Path
p=Path(output_dir).parent.parent/'revisions'/'000001.blend'
p.write_bytes(b'should be read-only')
""","Read-only snapshot test")
    assert not bad["ok"] and bad["head"]==1,bad
    assert sessions.query(sid,1,"inspect")["ok"]
    print("Restricted Blender worker smoke passed",sid)

if __name__=="__main__":
    main()
