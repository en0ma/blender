"""Local stdio MCP interface. No arbitrary script or filesystem execution tool."""
import json
from mcp.server.fastmcp import FastMCP, Image
from production.spec import CATALOG,plan
from production.jobs import run_job,get_job,preview_path

server=FastMCP("Blender Production",instructions=(
    "Discover supported skills, plan a bounded JSON job, run it, inspect the quality report "
    "and view previews. Rejected jobs are not approved assets. No semantic quality claim is made."))

@server.tool()
def list_skills() -> str:
    """Return supported skills, parameter ranges and defaults."""
    return json.dumps(CATALOG)

@server.tool()
def plan_production(spec: dict) -> str:
    """Validate a production specification and return deterministic steps without rendering."""
    return json.dumps(plan(spec))

@server.tool()
def execute_production(spec: dict) -> str:
    """Run a bounded production job and return the acceptance report, artifact hashes and ID."""
    return json.dumps(run_job(spec))

@server.tool()
def inspect_job(job_id: str) -> str:
    """Retrieve a previously completed local job manifest by ID."""
    return json.dumps(get_job(job_id))

@server.tool()
def view_preview(job_id: str, view: str) -> Image:
    """Return a rendered PNG to a vision-capable MCP client."""
    return Image(path=str(preview_path(job_id,view)))

if __name__=="__main__":
    server.run(transport="stdio")
