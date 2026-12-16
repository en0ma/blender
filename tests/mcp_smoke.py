"""Real MCP stdio round trip and Blender execution."""
import asyncio
from datetime import timedelta
import json
import os
from pathlib import Path
import sys
from mcp import ClientSession,StdioServerParameters
from mcp.client.stdio import stdio_client

async def main():
    root=Path(__file__).resolve().parents[1]
    params=StdioServerParameters(command=sys.executable,args=["-m","production.mcp_server"],
                                 cwd=str(root),env=dict(os.environ))
    async with stdio_client(params) as (read,write):
        async with ClientSession(read,write,read_timeout_seconds=timedelta(seconds=360)) as session:
            await session.initialize()
            listed=await session.list_tools()
            assert {t.name for t in listed.tools}=={"list_skills","plan_production","execute_production","inspect_job","view_preview"}
            spec=json.loads((root/"examples"/"sculpture.json").read_text())
            async def call(name,args):
                result=await session.call_tool(name,args)
                assert not result.isError, result
                return json.loads(result.content[0].text)
            catalog=await call("list_skills",{})
            assert spec["skill"] in catalog
            planned=await call("plan_production",{"spec":spec})
            assert planned["spec"]["skill"]==spec["skill"]
            invalid=await session.call_tool("plan_production",{"spec":{"skill":"execute_python"}})
            assert invalid.isError
            job=await call("execute_production",{"spec":spec})
            assert job["status"]=="accepted",job
            fetched=await call("inspect_job",{"job_id":job["job_id"]})
            assert fetched["artifacts"]==job["artifacts"]
            image=await session.call_tool("view_preview",{"job_id":job["job_id"],"view":"front"})
            assert not image.isError and any(c.type=="image" and c.mimeType=="image/png" for c in image.content),image
            print("MCP protocol and Blender production passed:",job["job_id"])

if __name__=="__main__":
    asyncio.run(main())
