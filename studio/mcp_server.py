"""Opt-in local stdio MCP server for trusted agents only."""
import json
from mcp.server.fastmcp import FastMCP,Image
from studio import sessions

server=FastMCP("Blender Trusted Studio",instructions=(
    "Work iteratively: create a session, inspect Blender RNA, generate original bpy code, "
    "execute against the current revision, inspect geometry and render images, critique the "
    "actual output, and revise. Never equate technical flags with artistic quality. "
    "Code execution has the local user's privileges and is not sandboxed."))

@server.tool()
def create_scene()->str:
    """Create an empty editable Blender scene and return its session ID and revision."""
    return json.dumps(sessions.create_session())

@server.tool()
def scene_history(session_id:str)->str:
    """List scene revision history and current head."""
    return json.dumps(sessions.state(session_id))

@server.tool()
def execute_bpy(session_id:str,expected_revision:int,code:str,message:str="Agent edit")->str:
    """Execute TRUSTED arbitrary Blender Python; commit a new scene revision on success."""
    return json.dumps(sessions.execute(session_id,expected_revision,code,message))

@server.tool()
def inspect_scene(session_id:str,revision:int,detail:bool=False)->str:
    """Inspect objects, native modifiers, materials, animation and optional evaluated topology."""
    return json.dumps(sessions.query(session_id,revision,"inspect",detail=detail))

@server.tool()
def discover_api(session_id:str,revision:int,symbol:str)->str:
    """Discover bpy.types or bpy.ops and actual Blender RNA properties/methods."""
    return json.dumps(sessions.query(session_id,revision,"api",symbol=symbol))

@server.tool()
def render_scene(session_id:str,revision:int,frame:int=1,resolution:int=512,
                 direction:list[float]|None=None,objects:list[str]|None=None)->str:
    """Render a revision and return image attempt ID and technical flags. No scene mutation."""
    return json.dumps(sessions.query(session_id,revision,"render",frame=frame,
                                     resolution=resolution,direction=direction,objects=objects))

@server.tool()
def view_render(session_id:str,attempt_id:str)->Image:
    """Return the actual PNG for multimodal review."""
    return Image(path=str(sessions.preview(session_id,attempt_id)))

@server.tool()
def checkout_revision(session_id:str,expected_revision:int,revision:int)->str:
    """Roll back or branch from a previous revision without deleting subsequent snapshots."""
    return json.dumps(sessions.checkout(session_id,expected_revision,revision))

if __name__=="__main__":
    sessions.enabled()
    server.run(transport="stdio")
